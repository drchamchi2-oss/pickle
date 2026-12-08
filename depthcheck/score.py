"""Exit model and scoring.

The question: "I hold $X of this token. How much can leave right now, how long
until I am out, and what does getting out cost me?" Every number is derived from
a cited field, and every hole is reported as a hole.

The cost has three parts, because a thin token is expensive in three different
ways and only the first two show up on a chart:

    cost = spread                    fixed friction (an AMM / aggregator spread)
         + square-root market impact  per tranche, at 10% of daily volume
         + timing risk               sigma * sqrt(days) while you are still exposed

The third term is what makes a long tail honest. A position that takes 92 days to
leave is not expensive because the spread is wide; it is expensive because the
price can move 48% (one sigma) while you wait.
"""
from __future__ import annotations

import math
import statistics
from datetime import datetime, timezone

INCINERATOR = "1nc1nerator11111111111111111111111111111111"

WEIGHTS = {"depth": 0.30, "turnover": 0.18, "concentration": 0.20, "authority": 0.16, "drawdown": 0.16}
TRANCHE_OF_ADV = 0.10
SPREAD_BPS = 30.0
DEFAULT_SIGMA = 0.05
# A component is floored here so one true zero (no turnover at all) cannot zero the
# whole score and hide the other four readings.
COMPONENT_FLOOR = 0.5
MIN_CONFIDENCE = 0.6


class InsufficientData(RuntimeError):
    """Not enough measured inputs to answer the exit question at all."""


def _pct(x: float | None) -> float | None:
    return None if x is None else x / 100.0


def _log_scale(value: float | None, best: float, worst: float) -> float:
    """100 at `best`, 0 at `worst`, log-interpolated in between."""
    if value is None or value <= 0:
        return 0.0
    lo, hi = sorted((best, worst))
    v = min(max(value, lo), hi)
    span = math.log(hi / lo)
    frac = math.log(v / lo) / span if span else 0.0
    return 100.0 * (frac if best > worst else 1 - frac)


def price_series(chart: dict | None) -> list[float]:
    return [p[1] for p in (chart or {}).get("prices", []) if p and p[1]]


def daily_volatility(prices: list[float]) -> float | None:
    if len(prices) < 3:
        return None
    rets = [math.log(prices[i] / prices[i - 1]) for i in range(1, len(prices))
            if prices[i - 1] > 0 and prices[i] > 0]
    return statistics.pstdev(rets) if len(rets) > 1 else None


def max_drawdown(prices: list[float]) -> float:
    peak, worst = 0.0, 0.0
    for p in prices:
        peak = max(peak, p)
        if peak:
            worst = min(worst, p / peak - 1)
    return worst


def exit_plan(position_usd: float, adv_usd: float | None, liquidity_usd: float | None,
              sigma_daily: float | None, spread_bps: float = SPREAD_BPS,
              tranche: float = TRANCHE_OF_ADV) -> dict:
    """Two different ceilings, plus the cost of the time spent between them.

    - Right now: selling into the deepest pools moves the price. For a constant
      product pool, selling a fraction f of the quote reserve costs about 2f.
    - Over days: tranching at 10% of daily volume sets how long you stay exposed.
    - While exposed: sigma * sqrt(days) is one standard deviation of drift.
    """
    position_usd = float(position_usd)
    sigma = sigma_daily if sigma_daily and sigma_daily > 0 else None
    usable_sigma = sigma if sigma is not None else DEFAULT_SIGMA

    pool_share = (position_usd / liquidity_usd) if liquidity_usd and liquidity_usd > 0 else None
    immediate_impact = (2 * pool_share) if pool_share is not None else None

    if position_usd <= 0:
        # Nothing to sell: no impact, no time, no cost. (A cost in basis points of a
        # zero position would otherwise be a big number multiplied by zero.)
        capacity = days = participation = tranche_bps = timing_bps = 0.0
    elif adv_usd and adv_usd > 0:
        capacity = adv_usd * tranche
        days = position_usd / capacity
        participation = tranche
        tranche_bps = usable_sigma * math.sqrt(participation) * 10_000
        timing_bps = usable_sigma * math.sqrt(max(days, 0.0)) * 10_000
    else:
        capacity = days = participation = tranche_bps = timing_bps = None

    spread_eff = spread_bps if position_usd > 0 else 0.0
    total_bps = (spread_eff + (tranche_bps or 0.0) + (timing_bps or 0.0)) if tranche_bps is not None else None
    if position_usd <= 0:
        total_bps = 0.0
    return {
        "position_usd": position_usd,
        "adv_usd": adv_usd,
        "liquidity_usd": liquidity_usd,
        "pool_share": pool_share,
        "immediate_impact_pct": immediate_impact,
        "daily_capacity_usd": capacity,
        "days_to_exit": days,
        "participation": participation,
        "sigma_daily": sigma,
        "sigma_assumed": 0.05 if sigma is None else None,
        "spread_bps": spread_eff,
        "tranche_impact_bps": tranche_bps,
        "timing_risk_bps": timing_bps,
        "cost_breakdown_bps": {"spread": spread_eff, "tranche_impact": tranche_bps, "timing_risk": timing_bps},
        "cost_bps": total_bps,
        "cost_usd": (position_usd * total_bps / 10_000) if total_bps is not None else None,
        "liquidity_1pct_usd": (liquidity_usd * 0.01) if liquidity_usd else None,
    }


def combine(parts: dict[str, float | None], weights: dict[str, float] | None = None) -> tuple[float, float]:
    """Weighted geometric mean over the components we actually measured.

    Weights are renormalised over the measured subset, so an unmeasured field
    cannot masquerade as an average 50. What is left is reported as `confidence`:
    the share of the model's weight that was backed by data.
    """
    weights = weights or WEIGHTS
    measured = {k: v for k, v in parts.items() if v is not None}
    total_weight = sum(weights[k] for k in measured)
    if total_weight <= 0:
        raise InsufficientData("none of the five inputs could be measured")
    score = math.exp(sum((weights[k] / total_weight) * math.log(max(v, COMPONENT_FLOOR))
                         for k, v in measured.items()))
    return score, min(1.0, total_weight)


def verdict_for(score: float, confidence: float) -> str:
    if confidence < MIN_CONFIDENCE:
        return "Not enough data to call it."
    if score >= 70:
        return "You can get out."
    if score >= 45:
        return "Exits work, but size down."
    return "The door is narrower than it looks."


def analyse(token: dict, market: dict | None, chart: dict | None, mint: dict | None,
            holders: list[dict] | None, onchain: dict, position_usd: float,
            sources: dict, tranche: float = TRANCHE_OF_ADV) -> dict:
    md = (market or {}).get("market_data") or {}
    price = (md.get("current_price") or {}).get("usd")
    mcap = (md.get("market_cap") or {}).get("usd")
    fdv = (md.get("fully_diluted_valuation") or {}).get("usd")
    adv = (md.get("total_volume") or {}).get("usd")
    chg_24h = _pct(md.get("price_change_percentage_24h"))
    chg_30d = _pct(md.get("price_change_percentage_30d"))

    prices = price_series(chart)
    sigma = daily_volatility(prices)
    drawdown = max_drawdown(prices) if prices else None

    pool_block = onchain.get("pools") or {}
    pools = pool_block.get("pools") or []
    liquidity = pool_block.get("total_reserve_usd") or None
    if not adv and pool_block.get("total_volume_24h"):
        # No market record (mint-only lookup): the deepest pools' own 24h volume is
        # a lower bound on turnover, and saying so beats leaving the leg blank.
        adv = pool_block["total_volume_24h"]
        adv_source = "pools"
    else:
        adv_source = "coingecko" if adv else None
    turnover = (adv / mcap) if (adv and mcap) else None

    info = onchain.get("info") or {}
    top10_share = info.get("top10_pct")
    top10_source = "coingecko-onchain" if top10_share is not None else None
    if top10_share is None and holders and mint and mint.get("supply_raw"):
        cleaned = [h for h in holders if h.get("address") != INCINERATOR]
        if cleaned:
            top10_share = sum(h.get("amount", 0) for h in cleaned) / mint["supply_raw"]
            top10_source = "solana-rpc"

    if mint is not None:
        mint_authority = mint.get("mint_authority")
        freeze_authority = mint.get("freeze_authority")
        authority_source = "solana-rpc"
        authority_known = True
    elif info.get("authority_known"):
        mint_authority = info.get("mint_authority")
        freeze_authority = info.get("freeze_authority")
        authority_source = "coingecko-onchain"
        authority_known = True
    else:
        mint_authority = freeze_authority = authority_source = None
        authority_known = False

    plan = exit_plan(position_usd, adv, liquidity, sigma, tranche=tranche)

    parts: dict[str, float | None] = {
        "depth": None if plan["pool_share"] is None else _log_scale(plan["pool_share"], 0.001, 0.10),
        "turnover": None if not turnover else _log_scale(turnover, 0.20, 0.002),
        "concentration": None if top10_share is None else max(0.0, min(100.0, 100.0 * (1 - (top10_share - 0.30) / 0.60))),
        "authority": (100.0 - (55.0 if mint_authority else 0.0) - (30.0 if freeze_authority else 0.0))
        if authority_known else None,
        "drawdown": None if drawdown is None else max(0.0, min(100.0, 100.0 + drawdown * 125.0)),
    }
    score, confidence = combine(parts)
    if confidence < 1.0:
        missing = [k for k, v in parts.items() if v is None]
    else:
        missing = []

    public_token = {k: v for k, v in token.items() if not k.startswith("_")}
    return {
        "token": public_token,
        "as_of": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "price": price, "market_cap": mcap, "fdv": fdv, "adv": adv, "adv_source": adv_source,
        "turnover": turnover, "change_24h": chg_24h, "change_30d": chg_30d,
        "sigma_daily": sigma, "max_drawdown_30d": drawdown,
        "liquidity_usd": liquidity, "pools": pools, "pools_count": pool_block.get("count"),
        "liquidity_basis": pool_block.get("liquidity_basis"),
        "pools_seen": pool_block.get("pools_seen"),
        "holder_count": info.get("holders_count"), "top10_share": top10_share,
        "top10_source": top10_source,
        "mint_authority": mint_authority, "freeze_authority": freeze_authority,
        "authority_source": authority_source,
        "plan": plan,
        "score": round(score, 1),
        "confidence": round(confidence, 2),
        "missing": missing,
        "verdict": verdict_for(score, confidence),
        "components": {k: (None if v is None else round(v, 1)) for k, v in parts.items()},
        "weights": WEIGHTS,
        "assumptions": {"tranche_of_adv": tranche, "spread_bps": SPREAD_BPS,
                        "sigma_fallback": DEFAULT_SIGMA, "component_floor": COMPONENT_FLOOR},
        "sources": sources,
    }
