#!/usr/bin/env python3
"""DepthCheck - can you actually get out of that Solana token position?

    python app.py check BONK --size 5000      # print the memo
    python app.py serve --port 8000           # local web UI
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from depthcheck import data, score  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def build_report(query: str, size: float = 5000.0, days: int = 30) -> dict:
    token = data.resolve_token(query)
    sources: dict[str, str] = {}

    market, src = data.coin_market(token["id"])
    sources["market"] = src

    # A ticker resolves to a coin id; the mint address lives on the coin record.
    if not token.get("mint"):
        platforms = (market.get("platforms") or {})
        token["mint"] = platforms.get("solana") or None
    if not token.get("mint"):
        raise DepthCheckError(
            f"{token['name']} ({token['symbol']}) has no Solana mint on record, and DepthCheck only "
            "scores SPL tokens. Try a Solana token ticker or paste the mint address."
        )

    chart = None
    try:
        chart, src = data.market_chart(token["id"], days)
        sources["chart"] = src
    except data.FetchError as exc:
        sources["chart"] = f"unavailable ({exc.status})"

    mint, mint_src = None, None
    if token.get("mint"):
        try:
            mint, mint_src = data.mint_info(token["mint"])
            sources["mint"] = mint_src
        except data.FetchError as exc:
            sources["mint"] = f"unavailable ({exc.status})"

    holders, holder_src = None, None
    if token.get("mint"):
        try:
            holders, holder_src = data.largest_accounts(token["mint"])
            sources["holders_rpc"] = holder_src
        except data.FetchError as exc:
            sources["holders_rpc"] = f"unavailable ({exc.status})"

    onchain: dict = {}
    if token.get("mint"):
        try:
            onchain["info"], sources["token_info"] = data.onchain_token_info(token["mint"])
        except data.FetchError as exc:
            sources["token_info"] = f"unavailable ({exc.status})"
        try:
            onchain["pools"], sources["pools"] = data.onchain_pools(token["mint"])
        except data.FetchError as exc:
            sources["pools"] = f"unavailable ({exc.status})"

    return score.analyse(token, market, chart, mint, holders, onchain, size, sources)


def _fmt(v, kind="usd", digits=2):
    if v is None:
        return "n/a"
    if kind == "days":
        if v < 1 / 24:
            return f"{v*24*60:.0f} minutes"
        if v < 1:
            return f"{v*24:.1f} hours"
        return f"{v:.2f} days"
    if kind == "usd":
        if abs(v) >= 1_000_000:
            return f"${v/1_000_000:,.2f}M"
        if abs(v) >= 1_000:
            return f"${v:,.0f}"
        return f"${v:,.4f}" if abs(v) < 1 else f"${v:,.{digits}f}"
    if kind == "pct":
        return f"{v*100:.2f}%"
    if kind == "bps":
        return f"{v:,.0f} bps"
    return str(v)


def render_memo(r: dict) -> str:
    t, p, s = r["token"], r["plan"], r["components"]
    lines = [
        f"# {t['name']} ({t['symbol']}) - exit check",
        "",
        f"**{r['verdict']}**  ·  Exit score **{r['score']}/100**  ·  as of {r['as_of']}",
        "",
    ]
    if p:
        lines += [
            f"- Position **{_fmt(p['position_usd'])}** is **{_fmt(p['pool_share'], 'pct') if p['pool_share'] is not None else 'n/a'}** of the "
            f"{_fmt(p['liquidity_usd'])} across the {r.get('pools_count') or 20} deepest pools, roughly **{_fmt(p['immediate_impact_pct'], 'pct') if p['immediate_impact_pct'] is not None else 'n/a'}** of price impact in one go.",
            f"- Spread over time: about **{_fmt(p['days_to_exit'], 'days')}** to exit at 10% of daily volume "
            f"({_fmt(p['daily_capacity_usd'])}/day), costing **{_fmt(p['cost_bps'], 'bps')}** ({_fmt(p['cost_usd'])}).",
        ]
    lines += [
        f"- 24h volume {_fmt(r['adv'])} against a {_fmt(r['market_cap'])} market cap "
        f"(turnover {_fmt(r['turnover'], 'pct') if r['turnover'] else 'n/a'}).",
        f"- Top-10 holders {_fmt(r['top10_share'], 'pct') if r['top10_share'] is not None else 'n/a'} "
        f"across {r['holder_count'] if r['holder_count'] else 'n/a'} holders.",
        f"- Mint authority {r['mint_authority'] or 'revoked'}; freeze authority {r['freeze_authority'] or 'revoked'}.",
        f"- 30d drawdown {_fmt(r['max_drawdown_30d'], 'pct') if r['max_drawdown_30d'] is not None else 'n/a'}.",
        "",
        "## Pools (deepest first)",
        "",
        "| Pool | DEX | Reserve | 24h volume |",
        "| --- | --- | --- | --- |",
    ]
    for pool in (r.get("pools") or [])[:5]:
        lines.append(f"| {pool['name']} | {pool['dex']} | {_fmt(pool['reserve_usd'])} | {_fmt(pool['volume_24h'])} |")
    lines += [
        "",
        "## Components",
        "",
        "| Component | Score | Weight |",
        "| --- | --- | --- |",
    ]
    for k, v in s.items():
        lines.append(f"| {k} | {v} | {r['weights'][k]*100:.0f}% |")
    lines += ["", "## Sources", ""]
    for k, v in r["sources"].items():
        lines.append(f"- {k}: `{v}`")
    lines += ["", "_Data: [CoinGecko API](https://www.coingecko.com/en/api). Model: 10% ADV tranching, "
              "square-root market impact, 30 bps spread assumption._"]
    return "\n".join(lines)


UI = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DepthCheck - can you get out?</title>
<style>
 :root{--bg:#0b0d10;--card:#14181d;--line:#232a33;--txt:#e8edf3;--dim:#8a97a6;--good:#37d67a;--warn:#f5a524;--bad:#f4526a}
 *{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
 .wrap{max-width:880px;margin:0 auto;padding:40px 20px 80px}
 h1{font-size:26px;margin:0 0 6px}h1 span{color:var(--dim);font-weight:400}
 .sub{color:var(--dim);margin:0 0 24px}
 form{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:28px}
 input{background:var(--card);border:1px solid var(--line);color:var(--txt);padding:12px 14px;border-radius:10px;font-size:15px}
 input[name=q]{flex:1 1 240px}input[name=size]{width:150px}
 button{background:var(--txt);color:#0b0d10;border:0;padding:12px 20px;border-radius:10px;font-weight:600;cursor:pointer}
 .card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;margin-bottom:16px}
 .row{display:flex;gap:20px;align-items:center;flex-wrap:wrap}
 .score{font-size:44px;font-weight:700;line-height:1}
 .verdict{font-size:20px;font-weight:600}
 .pill{display:inline-block;padding:3px 9px;border-radius:999px;font-size:12px;border:1px solid var(--line);color:var(--dim)}
 table{width:100%;border-collapse:collapse;font-size:14px}td{padding:7px 0;border-bottom:1px solid var(--line)}
 td:last-child{text-align:right;font-variant-numeric:tabular-nums}
 .k{color:var(--dim)}
 .bar{height:6px;background:#1d242c;border-radius:4px;overflow:hidden;margin-top:6px}
 .bar>i{display:block;height:100%}
 .src{font-size:12px;color:var(--dim);word-break:break-all}
 .err{color:var(--bad)}
 footer{margin-top:30px;color:var(--dim);font-size:12px}a{color:#7fb2ff}
</style></head><body><div class="wrap">
<h1>DepthCheck <span>- can you get out?</span></h1>
<p class="sub">Position size in, exit days and exit cost out. Live data from CoinGecko and Solana.</p>
<form id="f"><input name="q" placeholder="Ticker, CoinGecko id or Solana mint" value="BONK" autocomplete="off">
<input name="size" value="5000" inputmode="numeric"><button>Check</button></form>
<div id="out"></div>
<footer>Data: <a href="https://www.coingecko.com/en/api" target="_blank" rel="noreferrer">CoinGecko API</a> + Solana mainnet RPC. Model, not advice.</footer>
</div>
<script>
const f=document.getElementById('f'),out=document.getElementById('out');
const usd=v=>v==null?'n/a':Math.abs(v)>=1e6?'$'+(v/1e6).toFixed(2)+'M':Math.abs(v)>=1e3?'$'+Math.round(v).toLocaleString():'$'+v.toFixed(4);
const pct=v=>v==null?'n/a':(v*100).toFixed(2)+'%';
const bar=(v,c)=>`<div class="bar"><i style="width:${v}%;background:${c}"></i></div>`;
const colour=v=>v>=70?'var(--good)':v>=45?'var(--warn)':'var(--bad)';
async function go(q,size){
  out.innerHTML='<div class="card">Working… public endpoints are rate limited, this can take ~20s.</div>';
  try{
    const r=await fetch('/api/check?q='+encodeURIComponent(q)+'&size='+encodeURIComponent(size));
    const d=await r.json();
    if(d.error){out.innerHTML=`<div class="card err">${d.error}</div>`;return}
    const p=d.plan;const comp=Object.entries(d.components).map(([k,v])=>
      `<tr><td class="k">${k} <span class="pill">${Math.round(d.weights[k]*100)}%</span>${bar(v,colour(v))}</td><td>${v}</td></tr>`).join('');
    out.innerHTML=`<div class="card"><div class="row">
      <div class="score" style="color:${colour(d.score)}">${d.score}</div>
      <div><div class="verdict">${d.verdict}</div><div class="src">${d.token.name} (${d.token.symbol}) · ${d.as_of} UTC</div></div>
      </div></div>
      <div class="card"><table>
      <tr><td class="k">Position → share of pool</td><td>${usd(p.position_usd)} → ${pct(p.pool_share)}</td></tr>
      <tr><td class="k">One-shot price impact</td><td>${pct(p.immediate_impact_pct)}</td></tr>
      <tr><td class="k">Pool liquidity</td><td>${usd(d.liquidity_usd)}</td></tr>
      <tr><td class="k">Exit time at 10% of volume</td><td>${p.days_to_exit==null?'n/a':p.days_to_exit.toFixed(2)+' days'}</td></tr>
      <tr><td class="k">Exit cost</td><td>${p.cost_bps==null?'n/a':Math.round(p.cost_bps)+' bps · '+usd(p.cost_usd)}</td></tr>
      <tr><td class="k">24h volume / market cap</td><td>${usd(d.adv)} / ${usd(d.market_cap)}</td></tr>
      <tr><td class="k">Turnover</td><td>${pct(d.turnover)}</td></tr>
      <tr><td class="k">Top-10 holders</td><td>${pct(d.top10_share)}${d.holder_count?' · '+d.holder_count.toLocaleString()+' holders':''}</td></tr>
      <tr><td class="k">Mint / freeze authority</td><td>${d.mint_authority||'revoked'} / ${d.freeze_authority||'revoked'}</td></tr>
      <tr><td class="k">30d drawdown</td><td>${pct(d.max_drawdown_30d)}</td></tr></table></div>
      <div class="card"><table>${comp}</table></div>
      <div class="card src">${Object.entries(d.sources).map(([k,v])=>k+': '+v).join('<br>')}</div>`;
  }catch(e){out.innerHTML='<div class="card err">'+e+'</div>'}
}
f.addEventListener('submit',e=>{e.preventDefault();go(f.q.value,f.size.value)});
go('BONK','5000');
</script></body></html>"""


class DepthCheckError(RuntimeError):
    """A request we can answer clearly instead of scoring it wrongly."""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body: bytes, ctype="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        if parsed.path in ("/", "/index.html"):
            self._send(200, UI.encode(), "text/html; charset=utf-8")
            return
        if parsed.path == "/api/check":
            q = (qs.get("q") or ["BONK"])[0]
            size = float((qs.get("size") or ["5000"])[0].replace(",", "") or 0)
            try:
                report = build_report(q, size)
                self._send(200, json.dumps(report).encode())
            except (data.FetchError, DepthCheckError) as exc:
                msg = str(exc) if isinstance(exc, DepthCheckError) else f"{exc.status}: {exc.detail or exc.url}"
                self._send(200, json.dumps({"error": msg}).encode())
            except Exception as exc:  # noqa: BLE001
                self._send(200, json.dumps({"error": str(exc)}).encode())
            return
        if parsed.path == "/memo":
            q = (qs.get("q") or ["BONK"])[0]
            size = float((qs.get("size") or ["5000"])[0])
            self._send(200, render_memo(build_report(q, size)).encode(), "text/markdown; charset=utf-8")
            return
        self._send(404, b'{"error":"not found"}')

    def log_message(self, *args):  # quieter console
        pass


def main() -> int:
    ap = argparse.ArgumentParser(description="DepthCheck")
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("check", help="print a memo for one token")
    c.add_argument("query")
    c.add_argument("--size", type=float, default=5000.0)
    s = sub.add_parser("serve", help="run the local web UI")
    s.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()

    if args.cmd == "check":
        try:
            report = build_report(args.query, args.size)
        except DepthCheckError as exc:
            print(f"error: {exc}")
            return 2
        print(render_memo(report))
        return 0
    if args.cmd == "serve":
        srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
        print(f"DepthCheck on http://127.0.0.1:{args.port}")
        srv.serve_forever()
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
