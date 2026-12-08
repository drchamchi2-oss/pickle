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
$ python app.py check BONK --size 5000           $ python app.py check catcoin-6 --size 5000

**You can get out.**  score 71.6/100            **The door is narrower than it looks.**  score 15.6/100
$5,000 = 0.70% of $714,813 in 20 pools          $5,000 = 5.68% of $88,099 in 12 pools
~1.40% price impact in one go                   ~11.35% price impact in one go
~3 minutes to exit at 10% of daily volume       ~92 days to exit at 10% of daily volume
24h volume $21.18M vs $169.05M market cap       24h volume $543 vs $1.45M market cap
Top-10 holders 41.05%                           Top-10 holders 63.80%
```

Same position size, opposite verdicts. That gap is the product: the second token's
chart looks like the first one's, and the exit is not there.

## Why this is not another price dashboard

| Question | Where the answer comes from |
| --- | --- |
| How much can leave in one trade? | Sum of the deepest Solana pools' reserves, and your size as a share of it |
| How long until I am flat? | 10% of 24h volume per day, so days = position / (0.1 × ADV) |
| What does it cost? | Constant-product impact (≈2× pool share) + square-root impact per daily tranche + spread |
| Can the supply change under me? | Mint and freeze authority, read from the mint account on Solana |
| Is the float concentrated? | Holder distribution (top 10 / top 20) for the mint |
| Is it already falling? | 30-day drawdown and realized daily volatility |

The score is a weighted geometric mean of five components (depth 30%, turnover 18%,
holder concentration 20%, authority 16%, drawdown 16%). Weak in one place drags the
whole score down instead of being averaged away.

## Quick start

No dependencies beyond Python 3.10+.

```bash
cp .env.example .env                      # optional: add API keys
python app.py check BONK --size 5000      # memo in the terminal
python app.py serve --port 8000           # web UI at http://127.0.0.1:8000
python app.py check DezXAZ8...B263 --size 25000   # a mint address works too
```

## Configuration

| Variable | Default | What it does |
| --- | --- | --- |
| `COINGECKO_API_KEY` | none | CoinGecko demo or pro key. Without it the public endpoint is heavily rate limited. |
| `COINGECKO_ONCHAIN_BASE` | `https://api.geckoterminal.com/api/v2` | Pool and holder records. Point at `https://api.coingecko.com/api/v3/onchain` when using a key that covers on-chain endpoints. |
| `SOLANA_RPC_URL` | `https://api.mainnet-beta.solana.com` | RPC for mint authority and holder accounts. A keyed RPC removes the 429s. |
| `DEPTHCHECK_MIN_INTERVAL` | `2.2` | Seconds between outbound calls. |
| `DEPTHCHECK_CACHE` | `.cache` | Response cache; every figure is served from here inside its TTL. |

## How the CoinGecko API is used

- `GET /coins/{id}` — price, market cap, FDV, 24h volume, percentage changes. Drives
  turnover and the ADV leg of the exit model.
- `GET /coins/{id}/market_chart` — 30 days of daily closes for realized volatility and
  max drawdown.
- `GET /search` — ticker to coin id resolution.
- `GET /coins/{id}` → `platforms.solana` — the mint address, the key that unlocks the
  on-chain checks.
- On-chain records (`/networks/solana/tokens/{mint}/info`, `/pools`) — holder
  distribution and pool reserves: the two numbers that decide whether an exit is
  possible at all.

Every figure in the output carries the URL it came from, and the UI prints the
CoinGecko attribution beside the data.

## How Solana is used

- `getAccountInfo` on the mint, `jsonParsed`: mint authority, freeze authority,
  decimals, supply — read from mainnet, not from a listing page. A live mint authority
  can inflate the supply; a live freeze authority can freeze your token account.
- The mint address ties a CoinGecko coin to its Solana pools and holders. No mint, no
  score: the app says so instead of guessing.
- Planned: wallet connect, so the position size comes from the actual token balance
  instead of being typed in.

## Limitations, stated plainly

- The model is a model: an AMM approximation plus a square-root law, not a simulator,
  not advice.
- Public endpoints rate limit hard. Without keys a check takes 20–40 seconds and some
  calls return 429; that field becomes `n/a` rather than a made-up number. With an
  Analyst key and a keyed RPC it takes a couple of seconds.
- Pool coverage is the first page of pools per token, so liquidity is a lower bound and
  the impact number is the pessimistic case.
- SPL tokens only. Anything else is refused with the reason.

Data: [CoinGecko API](https://www.coingecko.com/en/api) and Solana mainnet RPC.
