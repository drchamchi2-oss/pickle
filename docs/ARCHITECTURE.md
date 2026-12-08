# Architecture

DepthCheck is four small pieces and one idea: every number in the output must be
traceable to the API call that produced it, and a call that fails must say so
instead of guessing.

```
                        user query: ticker | CoinGecko id | mint address
                                            |
                                    resolve_token()
                     (mint is checked on-chain, not against search noise)
                                            |
        +-------------------+---------------+---------------+-------------------+
        |                   |               |               |                   |
  CoinGecko market    CoinGecko chart   Solana RPC     CoinGecko on-chain   (fallbacks)
  /coins/{id}         /market_chart     getAccountInfo  /tokens/{mint}/info
  price, mcap,        daily closes      getTokenLargest /tokens/{mint}/pools
  volume, platforms   sigma, drawdown   mint/freeze     holders, reserves
        |                   |               |               |
        +-------------------+---------------+---------------+-------------------+
                                            |
                                     score.analyse()
        depth 30% . turnover 18% . concentration 20% . authority 16% . drawdown 16%
                    weighted geometric mean over what was measured
                                            |
              +-------------------+---------+---------+-------------------+
              |                   |                   |                   |
         CLI memo            JSON (--json)        local web UI        /memo endpoint
```

## Modules

| File | Responsibility |
| --- | --- |
| `app.py` | CLI (`check`, `serve`, `doctor`), report assembly, memo/HTML rendering, HTTP handler |
| `depthcheck/config.py` | `.env` parsing, base URLs, key handling, plan selection defaults |
| `depthcheck/data.py` | HTTP with retries, cache, plan fallback, CoinGecko + Solana + on-chain parsing, resolution |
| `depthcheck/score.py` | Exit model and the five-component score |
| `tests/` | 172 offline tests, real recorded payloads in `tests/fixtures/` |

The data layer returns `(payload, source_url)` from every function. The report
keeps those URLs in `sources`, and both the memo and the UI print them. The API
key is never part of a URL: it travels in a header, so a screenshot of the sources
panel cannot leak it.

## Which CoinGecko API a request goes to

A key is only valid on the API it belongs to, and the two APIs disagree about how
to say "wrong host":

| Key | API | Base | Header | Wrong-host answer |
| --- | --- | --- | --- | --- |
| none | public | `api.coingecko.com/api/v3` | – | – |
| demo | demo | `api.coingecko.com/api/v3` | `x-cg-demo-api-key` | 401 / `error_code 10002` |
| pro (Analyst+) | pro | `pro-api.coingecko.com/api/v3` | `x-cg-pro-api-key` | 400 / `error_code 10010` on the demo host, 401 on the pro host for a demo key |

`COINGECKO_PLAN=auto` (the default) sends the first request to the pro host and
switches to demo permanently when the answer is a key/host mismatch — 401, 403, or
a 400 carrying `error_code 10010`. A 400 for any other reason is a real error and
is not retried against the other host. `doctor` prints which host answered.

On-chain records follow the plan: a pro key reads them from
`pro-api.coingecko.com/api/v3/onchain`, everyone else from the public
GeckoTerminal API. `COINGECKO_ONCHAIN_BASE` overrides both.

## Degradation: what a failed call does

| Failed call | Component lost | What the report does |
| --- | --- | --- |
| `/coins/{id}` | turnover (and the ADV leg of the exit plan) | falls back to the pools' own 24h volume and labels it `adv_source: pools` |
| `/market_chart` | drawdown | drop the component, confidence 0.84 |
| `/tokens/{mint}/pools` | depth | drop the component, confidence 0.70 |
| `/tokens/{mint}/info` | concentration, authority (if RPC also down) | drop, confidence 0.64 or lower |
| `getAccountInfo` | authority | falls back to the on-chain record's `mint_authority` / `freeze_authority` |
| `getTokenLargestAccounts` | concentration (if on-chain info also lacks it) | drop the component |

Weights are renormalised over the components that were measured, and the report
carries `confidence` (the share of model weight backed by data) and `missing` (the
component names). Below 0.6 the verdict becomes "Not enough data to call it."
If nothing at all can be measured, the app raises instead of printing a number.

A "measured but bad" value is different from a missing one: `mint_authority: "no"`
from GeckoTerminal or `null` from the RPC means *revoked*, and scores 100 on that
component. Only a completely absent authority record is treated as unmeasured.

## The exit model

```
pool_share        = position / total reserve of the deepest pools
immediate impact  = 2 * pool_share                  (constant-product, one sale)
days              = position / (0.10 * 24h volume)  (tranche at 10% of ADV)
tranche impact    = sigma * sqrt(0.10)              (square-root law, bps)
timing risk       = sigma * sqrt(days)              (one sigma of drift while exposed)
cost              = spread(30 bps) + tranche impact + timing risk
```

Why timing risk is a separate line: a token that takes 73 days to leave is not
expensive because of its spread. It is expensive because an 11.7% daily volatility
compounds to roughly ±100% over 73 days. That is the number a thin token's chart
hides, and it is why a CAT exit can cost more than the position itself.

The score is the weighted geometric mean of five 0–100 components — depth 30%,
turnover 18%, concentration 20%, authority 16%, drawdown 16% — with each component
floored at 0.5 so a single true zero cannot erase the other four readings. A weak
leg pulls the whole score down instead of being averaged away.

## Caching, retries, rate limits

- Every response is cached on disk (`.cache/`, TTL 60s–1h depending on the call),
  so a demo re-run is instant and repeated checks do not spend rate-limit budget.
- Cache writes go through a unique temp file per writer and an atomic `os.replace`,
  so a threaded server cannot serve a half-written record.
- Cache keys include a fingerprint of the API key (not the key), so two keys never
  share a record while the payload itself stays key-free.
- 429/5xx and network errors back off and retry; 401/403/400 fail fast so a bad key
  reports immediately instead of after four sleeps.
- Minimum interval between calls is 2.2s without a key and 0.15s with one.

## Testing

```
python -m unittest discover -s tests
```

The suite is offline. `tests/fixtures/` holds real payloads recorded from the live
APIs (CoinGecko market, chart, search, on-chain info and pools, Solana mint
account), so the parsers are tested against what the services actually send —
including the `"no"`-for-revoked quirk that would otherwise score every safe token
as unsafe. HTTP behaviour is tested by patching `urllib.request.urlopen`, not the
network.
