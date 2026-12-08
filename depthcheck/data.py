"""Data layer: CoinGecko (public, demo or pro) + Solana RPC, cached and polite.

Everything the product shows traces back to one of these calls, so each fetch
returns ``(payload, source_url)`` and the UI prints the URL next to the number.
Two rules keep that honest:

1. The API key never enters a URL. It travels in a header, so a printed source
   URL is safe to show, screenshot or paste into a submission.
2. A missing field is reported as missing. Nothing here invents a number to fill
   a hole; the scorer decides what a hole means.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .config import Config

CONFIG: Config = Config.from_env()

# Plan chosen by auto-detection (a pro key on the demo host is a 401, and the other
# way round too). ``None`` means "not yet decided"; the first 401 moves us to demo.
_PLAN: dict[str, str | None] = {"resolved": None}
_last_call = {"t": 0.0}
_throttle_lock = threading.Lock()
_MISS = object()


class FetchError(RuntimeError):
    """A call that did not come back with usable data."""

    def __init__(self, url: str, status: int | str, detail: str = ""):
        super().__init__(f"{status} {url} {detail}".strip())
        self.url = url
        self.status = status
        self.detail = detail


class ResolutionError(RuntimeError):
    """The query does not name anything we can score."""


def configure(config: Config) -> None:
    """Swap configuration (used by tests and by ``app.py --env``)."""
    global CONFIG
    CONFIG = config
    _PLAN["resolved"] = None
    _last_call["t"] = 0.0


def set_plan(plan: str | None) -> None:
    """Pin the plan auto-detection settled on (``None`` to re-detect)."""
    _PLAN["resolved"] = plan if plan in ("demo", "pro") else None


# ---------------------------------------------------------------- plan handling
def active_plan() -> str:
    """Which CoinGecko API a call would go to right now."""
    if not CONFIG.api_key:
        return "public"
    if CONFIG.plan in ("demo", "pro"):
        return CONFIG.plan
    return _PLAN["resolved"] or "pro"


def target_for(plan: str) -> tuple[str, dict[str, str]]:
    """Base URL and auth headers for a plan."""
    if plan == "pro":
        return CONFIG.pro_base, {"x-cg-pro-api-key": CONFIG.api_key}
    if plan == "demo":
        return CONFIG.public_base, {"x-cg-demo-api-key": CONFIG.api_key}
    return CONFIG.public_base, {}


def _key_fingerprint() -> str:
    if not CONFIG.api_key:
        return "public"
    return hashlib.sha256(CONFIG.api_key.encode()).hexdigest()[:10]


# ---------------------------------------------------------------------- cache
def _cache_path(key: str) -> str:
    digest = hashlib.sha256(key.encode()).hexdigest()[:24]
    os.makedirs(CONFIG.cache_dir, exist_ok=True)
    return os.path.join(CONFIG.cache_dir, f"{digest}.json")


def _cache_get(key: str, ttl: float) -> Any:
    try:
        with open(_cache_path(key), "r", encoding="utf-8") as fh:
            blob = json.load(fh)
        if time.time() - float(blob["t"]) <= ttl:
            return blob["v"]
    except (OSError, ValueError, KeyError, TypeError):
        return _MISS
    return _MISS


def _cache_put(key: str, value: Any) -> None:
    path = _cache_path(key)
    # A unique temp name per writer: two threads scoring two tokens at once must
    # not write into the same half-finished file.
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"t": time.time(), "v": value}, fh)
        os.replace(tmp, path)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass


# -------------------------------------------------------------------- network
def _throttle() -> None:
    interval = CONFIG.effective_min_interval
    with _throttle_lock:
        wait = interval - (time.time() - _last_call["t"])
        if wait > 0:
            time.sleep(wait)
        _last_call["t"] = time.time()


def _request(url: str, data: bytes | None = None, headers: dict | None = None,
             tries: int = 4, base_delay: float = 2.0) -> Any:
    hdrs = {"User-Agent": "depthcheck/0.2 (+https://github.com/)", "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    delay = base_delay
    last: Exception | None = None
    for attempt in range(max(1, tries)):
        _throttle()
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs)
            with urllib.request.urlopen(req, timeout=CONFIG.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (429, 500, 502, 503, 504) and attempt + 1 < tries:
                time.sleep(delay)
                delay *= 2
                continue
            detail = exc.reason
            try:
                body = exc.read().decode("utf-8", "replace")
                if body:
                    detail = body[:200]
            except Exception:  # noqa: BLE001 - body may already be consumed
                pass
            raise FetchError(url, exc.code, str(detail)) from exc
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            last = exc
            if attempt + 1 < tries:
                time.sleep(delay)
                delay *= 2
                continue
            break
    raise FetchError(url, "retry-exhausted", str(last or ""))


def _is_key_mismatch(exc: FetchError) -> bool:
    """True when the failure is 'this key belongs to the other API', not 'bad request'.

    CoinGecko answers a pro key sent to the demo host with 400 / error_code 10010
    and a message telling you to change the root URL; a demo key sent to the pro
    host is a 401. Both mean: try the other API.
    """
    if exc.status in (401, 403):
        return True
    if exc.status == 400:
        detail = (exc.detail or "").lower()
        return "10010" in detail or "pro-api.coingecko.com" in detail or "pro api" in detail
    return False


def cg(path: str, params: dict | None = None, ttl: float = 60.0) -> tuple[Any, str]:
    """GET a CoinGecko path. Returns ``(payload, url_without_key)``.

    In auto mode a 401/403 against the pro host means the key is a demo key, so the
    same request is retried once against the demo host and the choice is remembered
    for the rest of the process.
    """
    params = dict(params or {})
    qs = urllib.parse.urlencode(sorted(params.items())) if params else ""
    plan = active_plan()
    base, headers = target_for(plan)
    url = f"{base}{path}" + (f"?{qs}" if qs else "")
    cache_key = f"cg|{_key_fingerprint()}|{path}|{qs}"
    cached = _cache_get(cache_key, ttl)
    if cached is not _MISS:
        return cached, url
    try:
        payload = _request(url, headers=headers)
    except FetchError as exc:
        if CONFIG.plan == "auto" and plan == "pro" and _is_key_mismatch(exc):
            _PLAN["resolved"] = "demo"
            return cg(path, params, ttl)
        raise
    _cache_put(cache_key, payload)
    return payload, url


def solana(method: str, params: list, ttl: float = 300.0) -> tuple[Any, str]:
    cache_key = f"rpc|{method}|{json.dumps(params, sort_keys=True)}"
    cached = _cache_get(cache_key, ttl)
    if cached is not _MISS:
        return cached, CONFIG.rpc_url
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    payload = _request(CONFIG.rpc_url, data=body, headers={"Content-Type": "application/json"},
                       tries=2, base_delay=1.0)
    if not isinstance(payload, dict):
        raise FetchError(CONFIG.rpc_url, "bad-response", method)
    if payload.get("error"):
        raise FetchError(CONFIG.rpc_url, "rpc-error", json.dumps(payload["error"])[:200])
    result = payload.get("result")
    _cache_put(cache_key, result)
    return result, CONFIG.rpc_url


# ------------------------------------------------------------------- on-chain
def _onchain_target() -> tuple[str, dict[str, str]]:
    plan = active_plan()
    base = CONFIG.onchain_base_for(plan)
    headers: dict[str, str] = {}
    if CONFIG.api_key and base.startswith(CONFIG.pro_base):
        headers["x-cg-pro-api-key"] = CONFIG.api_key
    elif CONFIG.api_key and base.startswith(CONFIG.public_base) and CONFIG.plan != "public":
        headers["x-cg-demo-api-key"] = CONFIG.api_key
    return base, headers


def _num(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _authority(value: Any) -> str | None:
    """Normalise an authority field to an address or None (revoked).

    GeckoTerminal reports a revoked authority as the string ``"no"``; the Solana RPC
    reports it as JSON ``null``. Treating ``"no"`` as an address would score every
    safe token as if its mint could still be inflated.
    """
    if value is None or value is False:
        return None
    text = str(value).strip()
    if text.lower() in ("", "no", "none", "null", "false", "revoked", "0"):
        return None
    return text


def onchain_token_info(mint: str) -> tuple[dict, str]:
    """Holder distribution, authorities and the CoinGecko id for a Solana mint."""
    base, headers = _onchain_target()
    url = f"{base}/networks/solana/tokens/{mint}/info"
    cache_key = f"onchain|info|{mint}"
    cached = _cache_get(cache_key, 600)
    if cached is not _MISS:
        return cached, url
    payload = _request(url, headers=headers, tries=3)
    attrs = (payload.get("data") or {}).get("attributes") or {}
    holders = attrs.get("holders") or {}
    dist = holders.get("distribution_percentage") or {}
    top10 = _num(dist.get("top_10"))
    next10 = _num(dist.get("11_20"))
    out = {
        "holders_count": holders.get("count"),
        "top10_pct": (top10 / 100.0) if top10 is not None else None,
        "top20_pct": ((top10 or 0.0) + next10) / 100.0 if (top10 is not None and next10 is not None) else None,
        "holders_updated": holders.get("last_updated"),
        "mint_authority": _authority(attrs.get("mint_authority")),
        "freeze_authority": _authority(attrs.get("freeze_authority")),
        "authority_known": ("mint_authority" in attrs) or ("freeze_authority" in attrs),
        "coingecko_coin_id": attrs.get("coingecko_coin_id"),
        "symbol": attrs.get("symbol"),
        "name": attrs.get("name"),
        "decimals": attrs.get("decimals"),
    }
    _cache_put(cache_key, out)
    return out, url


def onchain_pools(mint: str, limit: int = 20) -> tuple[dict, str]:
    """Deepest pools for a mint: the ceiling on how much can leave in one trade.

    Only pools where this mint is the *base* token count. A pool quoted in the token
    (``MONERO / SOL`` when the token is SOL) does not sell your token: its reserve is
    the other asset's market, and counting it makes a major quote asset look
    bottomless. If the record holds no base-side pool at all, every pool is used and
    ``liquidity_basis`` says so.
    """
    base, headers = _onchain_target()
    url = f"{base}/networks/solana/tokens/{mint}/pools?page=1"
    cache_key = f"onchain|pools|{mint}|{limit}"
    cached = _cache_get(cache_key, 300)
    if cached is not _MISS:
        return cached, url
    payload = _request(url, headers=headers, tries=3)
    base_id = f"solana_{mint}"
    pools: list[dict] = []
    for entry in payload.get("data") or []:
        attrs = entry.get("attributes") or {}
        volume = attrs.get("volume_usd") or {}
        relationships = entry.get("relationships") or {}
        dex = ((relationships.get("dex") or {}).get("data") or {}).get("id")
        base_token = ((relationships.get("base_token") or {}).get("data") or {}).get("id")
        pools.append({
            "name": attrs.get("name"),
            "dex": dex,
            "reserve_usd": _num(attrs.get("reserve_in_usd")) or 0.0,
            "price_usd": attrs.get("base_token_price_usd"),
            "volume_24h": _num(volume.get("h24")) or 0.0,
            "token_side": "base" if base_token == base_id else "quote",
        })
    base_side = [p for p in pools if p["token_side"] == "base"]
    selected = base_side or pools
    selected.sort(key=lambda p: p["reserve_usd"], reverse=True)
    selected = selected[:limit]
    out = {
        "pools": selected,
        "count": len(selected),
        "total_reserve_usd": sum(p["reserve_usd"] for p in selected),
        "total_volume_24h": sum(p["volume_24h"] for p in selected),
        "liquidity_basis": "base" if base_side else "any",
        "pools_seen": len(pools),
    }
    _cache_put(cache_key, out)
    return out, url


# ------------------------------------------------------------------ resolution
_B58 = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")


def looks_like_mint(query: str) -> bool:
    q = query.strip()
    return 32 <= len(q) <= 44 and " " not in q and all(c in _B58 for c in q)


def _search(query: str) -> list[dict]:
    data, _ = cg("/search", {"query": query}, ttl=3600)
    hits = data.get("coins") or []
    return [h for h in hits if h.get("id")][:8]


def resolve_token(query: str, require_solana: bool = False) -> dict:
    """Return ``{'id','symbol','name','mint','via'}`` for a ticker, id or mint.

    A mint address is checked against the chain, not against a search result: a
    ticker search for a 43-character address returns noise, and naming the report
    after the wrong coin is worse than saying nothing.

    With ``require_solana`` a ticker whose first hits are other chains is walked
    over (up to three) and the query itself is tried as a coin id, because an id
    like ``catcoin-6`` is not always in the search index. A market payload already
    fetched on the way is handed back as ``_market`` so the caller need not ask twice.
    """
    q = (query or "").strip()
    if not q:
        raise ResolutionError("Give a ticker, a CoinGecko id or a Solana mint address.")
    if looks_like_mint(q):
        try:
            mint_info(q)
            return {"id": None, "symbol": "", "name": "", "mint": q, "via": "mint"}
        except FetchError as exc:
            if exc.status != "not-a-mint":
                # The address looks like a mint but the chain did not answer: say that
                # instead of pretending nothing matched the query.
                raise ResolutionError(
                    f"Could not read mint {q} from Solana ({exc.status}). Try again in a moment, "
                    "or point SOLANA_RPC_URL at a keyed RPC.") from exc
    hits = _search(q)
    for hit in (hits[:3] if require_solana else hits[:1]):
        try:
            market, url = coin_market(hit["id"])
        except FetchError:
            continue
        mint = (market.get("platforms") or {}).get("solana")
        if mint or not require_solana:
            return {"id": hit["id"], "symbol": (hit.get("symbol") or "").upper(),
                    "name": hit.get("name") or hit["id"], "mint": mint, "via": "search",
                    "_market": market, "_market_url": url}
    # The query may be a coin id that search does not index ("catcoin-6").
    market = url = None
    try:
        market, url = coin_market(q)
    except FetchError:
        market = None
    if market is not None:
        mint = (market.get("platforms") or {}).get("solana")
        if mint or not require_solana:
            return {"id": market.get("id") or q, "symbol": (market.get("symbol") or "").upper(),
                    "name": market.get("name") or q, "mint": mint, "via": "id",
                    "_market": market, "_market_url": url}
        if require_solana:
            raise ResolutionError(
                f"{market.get('name') or q} ({str(market.get('symbol') or '').upper()}) has no Solana mint "
                "on record, and DepthCheck only scores SPL tokens. Try a Solana token ticker or paste the mint address.")
    if hits:
        first = hits[0]
        raise ResolutionError(
            f"{first.get('name')} ({str(first.get('symbol') or '').upper()}) has no Solana mint on record, "
            "and DepthCheck only scores SPL tokens. Try a Solana token ticker or paste the mint address.")
    raise ResolutionError(f"No CoinGecko coin or Solana mint matches '{q}'.")


_COIN_PARAMS = {
    "localization": "false", "tickers": "false", "market_data": "true",
    "community_data": "false", "developer_data": "false", "sparkline": "false",
}


def coin_market(coin_id: str) -> tuple[dict, str]:
    return cg(f"/coins/{urllib.parse.quote(coin_id)}", _COIN_PARAMS, ttl=120)


def market_chart(coin_id: str, days: int = 30) -> tuple[dict, str]:
    return cg(f"/coins/{urllib.parse.quote(coin_id)}/market_chart",
              {"vs_currency": "usd", "days": str(days), "interval": "daily"}, ttl=600)


def mint_info(mint: str) -> tuple[dict, str]:
    """Mint authority, freeze authority, supply and decimals, from Solana itself."""
    res, url = solana("getAccountInfo", [mint, {"encoding": "jsonParsed"}], ttl=3600)
    try:
        info = res["value"]["data"]["parsed"]["info"]  # type: ignore[index]
    except (KeyError, TypeError):
        raise FetchError(url, "not-a-mint", mint) from None
    if "decimals" not in info:
        raise FetchError(url, "not-a-mint", mint)
    return {
        "mint_authority": info.get("mintAuthority"),
        "freeze_authority": info.get("freezeAuthority"),
        "supply_raw": int(info.get("supply", "0") or 0),
        "decimals": int(info.get("decimals", 0) or 0),
    }, url


def largest_accounts(mint: str, top: int = 10) -> tuple[list[dict], str]:
    res, url = solana("getTokenLargestAccounts", [mint], ttl=600)
    values = ((res or {}).get("value") or [])[:top]
    return [{"address": v.get("address"), "amount": int(v.get("amount", "0") or 0),
             "ui": v.get("uiAmountString")} for v in values], url


# ---------------------------------------------------------------------- doctor
def probe() -> list[dict]:
    """Ping each configured API with its own auth and report what answered."""
    results = []
    plans = [CONFIG.plan] if CONFIG.plan in ("demo", "pro") else (["pro", "demo"] if CONFIG.api_key else ["public"])
    for plan in plans:
        base, headers = target_for(plan)
        started = time.time()
        try:
            payload = _request(f"{base}/ping", headers=headers, tries=1)
            results.append({"plan": plan, "base": base, "ok": True, "status": 200,
                            "seconds": round(time.time() - started, 2), "detail": str(payload)[:80]})
        except FetchError as exc:
            results.append({"plan": plan, "base": base, "ok": False, "status": exc.status,
                            "seconds": round(time.time() - started, 2), "detail": exc.detail[:200]})
    return results
