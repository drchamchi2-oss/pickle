#!/usr/bin/env python3
"""DepthCheck - can you actually get out of that Solana token position?

    python app.py check BONK --size 5000      # print the memo
    python app.py check BONK --json           # machine-readable report
    python app.py doctor                      # is my API key working?
    python app.py serve --port 8000           # local web UI
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from depthcheck import data, score  # noqa: E402
from depthcheck.config import Config  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_SIZE = 1_000_000_000.0

UI = r"""<!doctype html>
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
 .warn{color:var(--warn);font-size:13px;margin-top:8px}
 .err{color:var(--bad)}
 h2{font-size:15px;color:var(--dim);text-transform:uppercase;letter-spacing:.06em;margin:0 0 10px}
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
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const usd=v=>v==null?'n/a':Math.abs(v)>=1e9?'$'+(v/1e9).toFixed(2)+'B':Math.abs(v)>=1e6?'$'+(v/1e6).toFixed(2)+'M':Math.abs(v)>=1e3?'$'+Math.round(v).toLocaleString():Math.abs(v)>=0.01?'$'+v.toFixed(2):'$'+v.toFixed(6);
const pct=v=>v==null?'n/a':(v*100).toFixed(2)+'%';
const num=v=>v==null?'n/a':Number(v).toLocaleString();
const days=v=>v==null?'n/a':v<1/24?Math.round(v*1440)+' min':v<1?(v*24).toFixed(1)+' h':v.toFixed(2)+' days';
const bar=(v,c)=>`<div class="bar"><i style="width:${Math.max(0,Math.min(100,v))}%;background:${c}"></i></div>`;
const colour=v=>v>=70?'var(--good)':v>=45?'var(--warn)':'var(--bad)';
async function go(q,size){
  out.innerHTML='<div class="card">Working… public endpoints are rate limited, this can take ~20s.</div>';
  try{
    const r=await fetch('/api/check?q='+encodeURIComponent(q)+'&size='+encodeURIComponent(size));
    const d=await r.json();
    if(d.error){out.innerHTML=`<div class="card err">${esc(d.error)}</div>`;return}
    const p=d.plan;
    const comp=Object.entries(d.components).map(([k,v])=>
      `<tr><td class="k">${esc(k)} <span class="pill">${Math.round(d.weights[k]*100)}%</span>${v==null?'':bar(v,colour(v))}</td><td>${v==null?'n/a':v}</td></tr>`).join('');
    const b=p.cost_breakdown_bps||{};
    const missing=(d.missing&&d.missing.length)?`<div class="warn">Not measured: ${d.missing.map(esc).join(', ')} — the score is scaled to the ${Math.round(d.confidence*100)}% of the model that was backed by data.</div>`:'';
    out.innerHTML=`<div class="card"><div class="row">
      <div class="score" style="color:${colour(d.score)}">${d.score}</div>
      <div><div class="verdict">${esc(d.verdict)}</div>
      <div class="src">${esc(d.token.name)} (${esc(d.token.symbol)}) · ${esc(d.as_of)} UTC · confidence ${Math.round(d.confidence*100)}%</div></div>
      </div>${missing}</div>
      <div class="card"><h2>The exit</h2><table>
      <tr><td class="k">Position → share of pool liquidity</td><td>${usd(p.position_usd)} → ${pct(p.pool_share)}</td></tr>
      <tr><td class="k">One-shot price impact</td><td>${pct(p.immediate_impact_pct)}</td></tr>
      <tr><td class="k">Pool liquidity</td><td>${usd(d.liquidity_usd)}${d.pools_count?' · '+d.pools_count+' pools':''}</td></tr>
      <tr><td class="k">Exit time at 10% of volume</td><td>${days(p.days_to_exit)}</td></tr>
      <tr><td class="k">Exit cost</td><td>${p.cost_bps==null?'n/a':Math.round(p.cost_bps)+' bps · '+usd(p.cost_usd)}</td></tr>
      <tr><td class="k">↳ spread / tranche impact / timing risk</td><td>${b.spread==null?'n/a':Math.round(b.spread)+' / '+(b.tranche_impact==null?'n/a':Math.round(b.tranche_impact))+' / '+(b.timing_risk==null?'n/a':Math.round(b.timing_risk))+' bps'}</td></tr>
      </table></div>
      <div class="card"><h2>The token</h2><table>
      <tr><td class="k">24h volume / market cap</td><td>${usd(d.adv)} / ${usd(d.market_cap)}</td></tr>
      <tr><td class="k">Turnover</td><td>${pct(d.turnover)}</td></tr>
      <tr><td class="k">Top-10 holders</td><td>${pct(d.top10_share)}${d.holder_count?' · '+num(d.holder_count)+' holders':''}</td></tr>
      <tr><td class="k">Mint / freeze authority</td><td>${esc(d.mint_authority||'revoked')} / ${esc(d.freeze_authority||'revoked')}</td></tr>
      <tr><td class="k">30d drawdown</td><td>${pct(d.max_drawdown_30d)}</td></tr>
      </table></div>
      <div class="card"><h2>Score components</h2><table>${comp}</table></div>
      <div class="card src"><h2>Sources</h2>${Object.entries(d.sources).map(([k,v])=>esc(k)+': '+esc(v)).join('<br>')}</div>`;
  }catch(e){out.innerHTML='<div class="card err">'+esc(e)+'</div>'}
}
f.addEventListener('submit',e=>{e.preventDefault();go(f.q.value,f.size.value)});
go('BONK','5000');
</script></body></html>"""


class DepthCheckError(RuntimeError):
    """A request we can answer clearly instead of scoring it wrongly."""


def parse_size(raw) -> float:
    try:
        value = float(str(raw).replace(",", "").replace("$", "").strip())
    except (TypeError, ValueError):
        raise DepthCheckError(f"Position size must be a number of dollars, got {raw!r}.") from None
    if not math.isfinite(value) or value <= 0:
        raise DepthCheckError("Position size must be greater than zero.")
    if value > MAX_SIZE:
        raise DepthCheckError(f"Position size above ${MAX_SIZE:,.0f} is not something this model handles.")
    return value


def build_report(query: str, size: float = 5000.0, days: int = 30) -> dict:
    size = parse_size(size)
    days = max(2, min(int(days), 365))
    token = data.resolve_token(query, require_solana=True)
    sources: dict[str, str] = {}

    market = token.pop("_market", None)
    market_url = token.pop("_market_url", None)
    if market is not None and market_url:
        sources["market"] = market_url

    mint = token.get("mint")
    onchain: dict = {}

    # A mint address carries no CoinGecko id; the on-chain record supplies one, and
    # that unlocks the market leg of the model.
    if mint:
        try:
            onchain["info"], sources["token_info"] = data.onchain_token_info(mint)
        except data.FetchError as exc:
            sources["token_info"] = f"unavailable ({exc.status})"
        info = onchain.get("info") or {}
        if not token.get("symbol") and info.get("symbol"):
            token["symbol"] = str(info["symbol"]).upper()
        if not token.get("name") and info.get("name"):
            token["name"] = info["name"]

    if market is None and not token.get("id"):
        coin_id = (onchain.get("info") or {}).get("coingecko_coin_id")
        if coin_id:
            token["id"] = coin_id

    if market is None and token.get("id"):
        try:
            market, src = data.coin_market(token["id"])
            sources["market"] = src
        except data.FetchError as exc:
            sources["market"] = f"unavailable ({exc.status})"

    if not mint:
        mint = ((market or {}).get("platforms") or {}).get("solana")
        token["mint"] = mint
    if not mint:
        raise DepthCheckError(
            f"{token.get('name') or query} ({token.get('symbol') or '?'}) has no Solana mint on record, and "
            "DepthCheck only scores SPL tokens. Try a Solana token ticker or paste the mint address.")

    chart = None
    if token.get("id"):
        try:
            chart, src = data.market_chart(token["id"], days)
            sources["chart"] = src
        except data.FetchError as exc:
            sources["chart"] = f"unavailable ({exc.status})"

    mint_info = None
    try:
        mint_info, src = data.mint_info(mint)
        sources["mint"] = src
    except data.FetchError as exc:
        sources["mint"] = f"unavailable ({exc.status})"

    holders = None
    try:
        holders, src = data.largest_accounts(mint)
        sources["holders_rpc"] = src
    except data.FetchError as exc:
        sources["holders_rpc"] = f"unavailable ({exc.status})"

    try:
        onchain["pools"], sources["pools"] = data.onchain_pools(mint)
    except data.FetchError as exc:
        sources["pools"] = f"unavailable ({exc.status})"

    report = score.analyse(token, market, chart, mint_info, holders, onchain, size, sources)
    report["data_plan"] = data.active_plan()
    report["window_days"] = days
    return report


def _fmt(v, kind: str = "usd", digits: int = 2) -> str:
    if v is None:
        return "n/a"
    if kind == "days":
        if v < 1 / 24 / 60:
            return "<1 minute"
        if v < 1 / 24:
            return f"{v * 24 * 60:.0f} minutes"
        if v < 1:
            return f"{v * 24:.1f} hours"
        return f"{v:.2f} days"
    if kind == "usd":
        a = abs(v)
        if a >= 1e9:
            return f"${v / 1e9:,.2f}B"
        if a >= 1e6:
            return f"${v / 1e6:,.2f}M"
        if a >= 1e3:
            return f"${v:,.0f}"
        if a >= 0.01:
            return f"${v:,.{digits}f}"
        return f"${v:.6f}"
    if kind == "pct":
        scaled = v * 100
        if 0 < abs(scaled) < 0.01:
            return f"{scaled:.4f}%"
        return f"{scaled:.2f}%"
    if kind == "bps":
        return f"{v:,.0f} bps"
    if kind == "count":
        return f"{v:,.0f}"
    return str(v)


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|")


def render_memo(r: dict) -> str:
    t, p, s = r["token"], r["plan"], r["components"]
    label = f"{t.get('name') or 'Unknown'} ({t.get('symbol') or '?'})"
    lines = [
        f"# {label} - exit check",
        "",
        f"**{r['verdict']}**  ·  Exit score **{r['score']}/100**  ·  confidence **{round(r['confidence'] * 100)}%**  ·  as of {r['as_of']}",
        "",
        "## The exit",
        "",
    ]
    if p["pool_share"] is not None:
        basis = " (no pool lists this token as the base asset, so every pool is counted)" \
            if r.get("liquidity_basis") == "any" else ""
        lines.append(
            f"- **{_fmt(p['position_usd'])}** is **{_fmt(p['pool_share'], 'pct')}** of the "
            f"**{_fmt(p['liquidity_usd'])}** of pool liquidity across {r.get('pools_count') or 'n/a'} pools"
            f"{basis} -> **{_fmt(p['immediate_impact_pct'], 'pct')}** price impact if sold in one go.")
    else:
        lines.append(f"- **{_fmt(p['position_usd'])}** position; pool liquidity unavailable, so the one-shot impact is not measured.")
    if p["days_to_exit"] is not None:
        lines.append(
            f"- At 10% of daily volume (**{_fmt(p['daily_capacity_usd'])}**/day) the exit takes "
            f"**{_fmt(p['days_to_exit'], 'days')}**.")
        b = p["cost_breakdown_bps"]
        lines.append(
            f"- Cost: **{_fmt(p['cost_bps'], 'bps')}** (**{_fmt(p['cost_usd'])}**) = spread {b['spread']:.0f}"
            f" + tranche impact {b['tranche_impact']:.0f} + timing risk {b['timing_risk']:.0f} bps"
            + (" (timing risk uses an assumed 5% daily volatility: no price history)" if p.get("sigma_assumed") else "") + ".")
        if p["cost_bps"] and p["cost_bps"] >= 10_000:
            lines.append(
                f"- The timing term alone is about **{_fmt(p['timing_risk_bps'] / 10_000, 'pct')}** of the position over "
                f"{_fmt(p['days_to_exit'], 'days')}: at this depth the exit is the loss.")
    else:
        lines.append("- No 24h volume on record, so the exit cannot be timed.")
    lines += [
        "",
        "## The token",
        "",
        f"- 24h volume {_fmt(r['adv'])} against a {_fmt(r['market_cap'])} market cap "
        f"(turnover {_fmt(r['turnover'], 'pct')})" + (" - volume from pool records" if r.get("adv_source") == "pools" else "") + ".",
        f"- Top-10 holders {_fmt(r['top10_share'], 'pct')}"
        + (f" across {_fmt(r['holder_count'], 'count')} holders" if r.get("holder_count") else "")
        + (f" ({r['top10_source']})" if r.get("top10_source") else "") + ".",
        f"- Mint authority {r['mint_authority'] or 'revoked'}; freeze authority {r['freeze_authority'] or 'revoked'}"
        + (f" ({r['authority_source']})" if r.get("authority_source") else " (not measured)") + ".",
        f"- {r.get('window_days', 30)}d drawdown {_fmt(r['max_drawdown_30d'], 'pct')}; daily volatility {_fmt(r['sigma_daily'], 'pct')}.",
        "",
        "## Pools (deepest first)",
        "",
        "| Pool | DEX | Reserve | 24h volume |",
        "| --- | --- | --- | --- |",
    ]
    for pool in (r.get("pools") or [])[:5]:
        lines.append(f"| {_cell(pool['name'])} | {_cell(pool['dex'])} | {_fmt(pool['reserve_usd'])} | {_fmt(pool['volume_24h'])} |")
    if not r.get("pools"):
        lines.append("| n/a | - | - | - |")
    lines += [
        "",
        "## Components",
        "",
        "| Component | Score | Weight |",
        "| --- | --- | --- |",
    ]
    for k, v in s.items():
        lines.append(f"| {k} | {v if v is not None else 'n/a'} | {r['weights'][k] * 100:.0f}% |")
    if r.get("missing"):
        lines += ["", f"Not measured: {', '.join(r['missing'])}. The score uses only the measured "
                      f"{round(r['confidence'] * 100)}% of the model's weight."]
    lines += ["", "## Sources", ""]
    for k, v in r["sources"].items():
        lines.append(f"- {k}: `{v}`")
    lines += ["", "_Data: [CoinGecko API](https://www.coingecko.com/en/api). Model: 10% ADV tranching, "
                  "square-root market impact, 30 bps spread assumption, sigma*sqrt(days) timing risk._"]
    return "\n".join(lines)


class Handler(BaseHTTPRequestHandler):
    server_version = "DepthCheck/0.2"

    def _send(self, code, body: bytes, ctype="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _error(self, code: int, message: str) -> None:
        self._send(code, json.dumps({"error": message}).encode())

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        if parsed.path in ("/", "/index.html"):
            self._send(200, UI.encode(), "text/html; charset=utf-8")
            return
        if parsed.path == "/api/health":
            self._send(200, json.dumps({"ok": True, "plan": data.active_plan(),
                                        "base": data.target_for(data.active_plan())[0]}).encode())
            return
        if parsed.path in ("/api/check", "/memo"):
            q = (qs.get("q") or ["BONK"])[0]
            raw_size = (qs.get("size") or ["5000"])[0]
            try:
                size = parse_size(raw_size)
                report = build_report(q, size)
            except (data.FetchError, data.ResolutionError, score.InsufficientData, DepthCheckError) as exc:
                message = str(exc) if not isinstance(exc, data.FetchError) else f"{exc.status}: {exc.detail or exc.url}"
                self._error(400 if isinstance(exc, DepthCheckError) else 200, message)
                return
            except Exception as exc:  # noqa: BLE001 - never leak a traceback to the page
                self._error(500, f"unexpected error: {exc}")
                return
            if parsed.path == "/memo":
                self._send(200, render_memo(report).encode(), "text/markdown; charset=utf-8")
            else:
                self._send(200, json.dumps(report).encode())
            return
        self._error(404, "not found")

    def log_message(self, *args):  # quieter console
        pass


def _doctor() -> int:
    cfg = data.CONFIG
    print("DepthCheck doctor")
    print(f"  .env file        {cfg.env_file or '(none)'}")
    print(f"  API key          {cfg.masked_key()}")
    print(f"  plan setting     {cfg.plan}")
    print(f"  public base      {cfg.public_base}")
    print(f"  pro base         {cfg.pro_base}")
    print(f"  on-chain base    {cfg.onchain_base_for('pro' if cfg.api_key else 'public')}")
    print(f"  Solana RPC       {cfg.rpc_url}")
    print(f"  cache dir        {cfg.cache_dir}")
    print(f"  min interval     {cfg.effective_min_interval}s")
    print()
    results = data.probe()
    winner = None
    for res in results:
        mark = "OK  " if res["ok"] else "FAIL"
        print(f"  [{mark}] {res['plan']:<7} {res['base']}  ({res['status']}, {res['seconds']}s)")
        if res["ok"] and winner is None:
            winner = res["plan"]
    if winner and cfg.plan == "auto":
        data.set_plan(winner)
    if not winner:
        print("\n  No endpoint answered. Check the key, or run without a key on the public endpoint.")
        return 1
    print(f"\n  Requests will go to the {winner} API.")
    if winner == "public":
        print("  Without a key the public endpoint allows ~1 call every few seconds; a check takes 20-40s.")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="DepthCheck")
    ap.add_argument("--env", help="path to a .env file to load before running")
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("check", help="print a memo for one token")
    c.add_argument("query")
    c.add_argument("--size", type=float, default=5000.0)
    c.add_argument("--days", type=int, default=30, help="price history window")
    c.add_argument("--json", action="store_true", help="print the report as JSON")
    s = sub.add_parser("serve", help="run the local web UI")
    s.add_argument("--port", type=int, default=8000)
    sub.add_parser("doctor", help="show configuration and test the API key")
    args = ap.parse_args(argv)

    if args.env:
        data.configure(Config.from_env(env_file=args.env))

    if args.cmd == "check":
        try:
            report = build_report(args.query, args.size, args.days)
        except (data.FetchError, data.ResolutionError, score.InsufficientData, DepthCheckError) as exc:
            reason = f"{exc.status}: {exc.detail or exc.url}" if isinstance(exc, data.FetchError) else str(exc)
            print(f"error: {reason}")
            return 2
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(render_memo(report))
        return 0
    if args.cmd == "serve":
        srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
        print(f"DepthCheck on http://127.0.0.1:{args.port}")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    if args.cmd == "doctor":
        return _doctor()
    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
