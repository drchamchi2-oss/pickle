# DepthCheck

**Can you actually get out of that Solana token?**

A token can look liquid on a chart and still trap you: the pool under it is thin,
the top ten wallets hold most of the float, and the mint key is still live. DepthCheck
answers the only question that matters when you are about to size a position:

> I hold $X. How much can leave right now, how long until I am out, and what does
> getting out cost me?

Give it a ticker, a CoinGecko id or a Solana mint address. It returns an exit score,
the numbers behind it, and the API call behind every figure.

```
$ python app.py check BONK --size 5000            $ python app.py check catcoin-6 --size 5000

**You can get out.**  score 71.4/100              **The door is narrower than it looks.**  score 14.9/100
$5,000 = 0.70% of $710,658 in 16 pools            $5,000 = 6.31% of $79,180 in 6 pools
~1.41% price impact in one go                     ~12.63% price impact in one go
~4 minutes to exit at 10% of daily volume         ~72.78 days to exit at 10% of daily volume
cost ~230 bps ($115.01)                           cost ~10,368 bps ($5,184)
24h volume $20.66M vs $171.07M market cap         24h volume $685 vs $1.46M market cap
Top-10 holders 41.05%                             Top-10 holders 63.79%
```

Same position size, opposite verdicts. That gap is the product: the second token's
chart looks like the first one's, and the exit is not there. The second run also
shows the part a chart hides best: once you are 73 days away from flat, the price
can move about ±100% (one sigma) while you wait, so **the exit is the loss**.

Built for the CoinGecko API × Superteam **Long Tail** hackathon (AI Agents track),
entirely inside the 1–15 Dec 2026 build window: no code predates it.

### What it looks like

Actual output of the three commands above, rendered to PNG (the terminal run is the
product's primary surface; each memo prints the API call behind every figure).

| BONK, $5k — exits clean | CAT, $5k — the exit is the loss | A raw mint address, $25k |
| --- | --- | --- |
| ![BONK exit check](docs/images/cli-bonk.png) | ![CAT exit check](docs/images/cli-cat.png) | ![mint-address check](docs/images/cli-mint-25k.png) |

## Why this is not another price dashboard

| Question | Where the answer comes from |
| --- | --- |
| How much can leave in one trade? | Sum of the deepest Solana pools' reserves, and your size as a share of it |
| How long until I am flat? | 10% of 24h volume per day, so days = position / (0.1 × ADV) |
| What does it cost? | Spread + square-root impact per daily tranche + sigma × sqrt(days) of timing risk |
| Can the supply change under me? | Mint and freeze authority, read from the mint account on Solana |
| Is the float concentrated? | Holder distribution (top 10 / top 20) for the mint |
| Is it already falling? | 30-day drawdown and realized daily volatility |

The score is a weighted geometric mean of five components (depth 30%, turnover 18%,
holder concentration 20%, authority 16%, drawdown 16%). Weak in one place drags the
whole score down instead of being averaged away. Whatever could not be measured is
left out of the mean and reported as a lower `confidence` — never as a silent 50.

## Quick start

No dependencies beyond Python 3.10+.

```bash
cp .env.example .env                      # add a CoinGecko key (optional but fast)
python app.py doctor                      # which CoinGecko API will answer?
python app.py check BONK --size 5000      # memo in the terminal
python app.py check BONK --json           # the same report as JSON, for agents
python app.py serve --port 8000           # web UI at http://127.0.0.1:8000
python app.py check DezXAZ8...B263 --size 25000   # a mint address works too
```

`.env` sits next to `app.py` and is read on start; real environment variables win
over it. Nothing else needs configuring.

## Configuration

| Variable | Default | What it does |
| --- | --- | --- |
| `COINGECKO_API_KEY` | none | Demo or pro (Analyst+) key. Without it the public endpoint is heavily rate limited. |
| `COINGECKO_PLAN` | `auto` | `auto` tries the pro host first and remembers a fallback to demo; pin `demo` or `pro` if you know. |
| `COINGECKO_ONCHAIN_BASE` | derived | Pool and holder records. Pro keys use `…/api/v3/onchain`; everyone else GeckoTerminal. |
| `SOLANA_RPC_URL` | `https://api.mainnet-beta.solana.com` | RPC for mint authority and holder accounts. A keyed RPC removes the 429s. |
| `DEPTHCHECK_MIN_INTERVAL` | `2.2` keyless, `0.15` keyed | Seconds between outbound calls. |
| `DEPTHCHECK_CACHE` | `.cache` | Response cache; every figure is served from here inside its TTL. |
| `DEPTHCHECK_TIMEOUT` | `30` | Per-request timeout in seconds. |

## How the CoinGecko API is used

- `GET /coins/{id}` — price, market cap, FDV, 24h volume, percentage changes. Drives
  turnover and the ADV leg of the exit model.
- `GET /coins/{id}/market_chart` — 30 days of daily closes for realized volatility and
  max drawdown.
- `GET /search` — ticker to coin id resolution.
- `GET /coins/{id}` → `platforms.solana` — the mint address, the key that unlocks the
  on-chain checks.
- `GET /onchain/networks/solana/tokens/{mint}/info` and `/pools` — holder
  distribution, mint/freeze authority, pool reserves: the numbers that decide whether
  an exit is possible at all.

**Authentication.** A demo key is sent as `x-cg-demo-api-key` to
`api.coingecko.com/api/v3`; a pro key as `x-cg-pro-api-key` to
`pro-api.coingecko.com/api/v3`. The key is never a query parameter, so the source
URLs printed in the output are safe to screenshot. `doctor` shows which host answers:

```
$ python app.py doctor
  [OK  ] pro     https://pro-api.coingecko.com/api/v3  (200, 0.13s)
  [FAIL] demo    https://api.coingecko.com/api/v3      (400, 0.14s)
  Requests will go to the pro API.
```

Every figure in the output carries the URL it came from, and the UI prints the
CoinGecko attribution beside the data.

## How Solana is used

- `getAccountInfo` on the mint, `jsonParsed`: mint authority, freeze authority,
  decimals, supply — read from mainnet, not from a listing page. A live mint authority
  can inflate the supply; a live freeze authority can freeze your token account.
  If the RPC refuses, the authority flags fall back to the on-chain record and the
  report says which source was used.
- `getTokenLargestAccounts` — holder concentration when the on-chain distribution is
  unavailable, with the incinerator address excluded from the top ten.
- The mint address ties a CoinGecko coin to its Solana pools and holders. No mint, no
  score: the app says so instead of guessing.

## How the exit cost is built

```
immediate impact = 2 × (position / pool liquidity)       one sale, constant product
days             = position / (0.10 × 24h volume)        10% of ADV per day
tranche impact   = sigma × sqrt(0.10)                    square-root law, bps
timing risk      = sigma × sqrt(days)                    one sigma of drift while exposed
cost             = 30 bps spread + tranche impact + timing risk
```

All three terms are printed, so a wide spread and a slow exit never look like the
same problem. `sigma` is the realized 30-day daily volatility; when there is no price
history the model falls back to 5% and says so.

## When the data is not there

Rate limits, 429s and delistings are normal, so the app treats a failed call as a
missing measurement, not as zero and not as average:

- `confidence` — the share of the model's weight backed by data (0–1).
- `missing` — which components could not be measured.
- below 0.6 confidence the verdict becomes "Not enough data to call it."

Every source line in the output says either the URL that answered or
`unavailable (429)`. `docs/ARCHITECTURE.md` has the full degradation table.

## Tests

```bash
python -m unittest discover -s tests
```

172 offline tests: the model's arithmetic, the parsers against real recorded payloads
(`tests/fixtures/`), the plan/auth fallback, the cache, the CLI exit codes and the HTTP
endpoints. No network access required.

## Limitations, stated plainly

- The model is a model: an AMM approximation, a square-root law and a one-sigma
  timing term. Not a simulator, not advice.
- Public endpoints rate limit hard. Without keys a check takes 10–40 seconds and some
  calls return 429; that field becomes `n/a` rather than a made-up number. With an
  Analyst key and a keyed RPC it takes about a second.
- Pool coverage is the first page of pools per token (20), and only pools with the
  token as the base asset count, so liquidity is a lower bound and the impact number
  is the pessimistic case.
- SPL tokens only. Anything else is refused with the reason.
- `getTokenLargestAccounts` is rejected by the public Solana RPC; without a keyed RPC
  the holder leg comes from CoinGecko's on-chain distribution instead.

Data: [CoinGecko API](https://www.coingecko.com/en/api) and Solana mainnet RPC.
Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Samples: [SAMPLE-OUTPUTS.md](SAMPLE-OUTPUTS.md). Terminal captures: [docs/images/](docs/images/).
