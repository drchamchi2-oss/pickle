# Sample outputs

Everything below is real output from this build, recorded 2026-12-08 with a CoinGecko
Analyst key (pro API) and the public Solana RPC. The RPC refuses
`getTokenLargestAccounts` with 429, which is why the holder leg comes from CoinGecko's
on-chain distribution — the report says so rather than hiding it.

Liquidity counts only pools where the token is the base asset, so a pool like
`MONERO / SOL` is not counted as SOL exit depth. BONK has 16 such pools out of the 20
on its first page.

## BONK — liquid

```
$ python app.py check BONK --size 5000
# Bonk (BONK) - exit check

**You can get out.**  ·  Exit score **71.4/100**  ·  confidence **100%**  ·  as of 2026-12-08T06:24:57+00:00

## The exit

- **$5,000** is **0.70%** of the **$710,658** of pool liquidity across 16 pools -> **1.41%** price impact if sold in one go.
- At 10% of daily volume (**$2.04M**/day) the exit takes **4 minutes**.
- Cost: **230 bps** (**$115.01**) = spread 30 + tranche impact 173 + timing risk 27 bps.

## The token

- 24h volume $20.43M against a $171.44M market cap (turnover 11.92%).
- Top-10 holders 41.05% across 1,015,276 holders (coingecko-onchain).
- Mint authority revoked; freeze authority revoked (solana-rpc).
- 30d drawdown -39.71%; daily volatility 5.47%.

## Pools (deepest first)

| Pool | DEX | Reserve | 24h volume |
| --- | --- | --- | --- |
| Bonk / SOL | orca | $188,106 | $410,572 |
| Bonk / USDC | meteora | $187,227 | $187,330 |
| Bonk / SOL | orca | $80,778 | $542.34 |
| Bonk / USDC | zerofi | $62,110 | $165,537 |
| Bonk / SOL | orca | $48,586 | $6,469 |

## Components

| Component | Score | Weight |
| --- | --- | --- |
| depth | 57.6 | 30% |
| turnover | 88.8 | 18% |
| concentration | 81.6 | 20% |
| authority | 100.0 | 16% |
| drawdown | 50.4 | 16% |

## Sources

- market: `https://pro-api.coingecko.com/api/v3/coins/bonk?community_data=false&developer_data=false&localization=false&market_data=true&sparkline=false&tickers=false`
- token_info: `https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/info`
- chart: `https://pro-api.coingecko.com/api/v3/coins/bonk/market_chart?days=30&interval=daily&vs_currency=usd`
- mint: `https://api.mainnet-beta.solana.com`
- holders_rpc: `unavailable (429)`
- pools: `https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/pools?page=1`

_Data: [CoinGecko API](https://www.coingecko.com/en/api). Model: 10% ADV tranching, square-root market impact, 30 bps spread assumption, sigma*sqrt(days) timing risk._
```

## CAT (catcoin-6) — thin

```
$ python app.py check catcoin-6 --size 5000
# Catcoin (CAT) - exit check

**The door is narrower than it looks.**  ·  Exit score **14.9/100**  ·  confidence **100%**  ·  as of 2026-12-08T06:24:58+00:00

## The exit

- **$5,000** is **6.31%** of the **$79,180** of pool liquidity across 6 pools -> **12.63%** price impact if sold in one go.
- At 10% of daily volume (**$68.70**/day) the exit takes **72.78 days**.
- Cost: **10,368 bps** (**$5,184**) = spread 30 + tranche impact 370 + timing risk 9968 bps.
- The timing term alone is about **99.68%** of the position over 72.78 days: at this depth the exit is the loss.

## The token

- 24h volume $687.01 against a $1.46M market cap (turnover 0.05%).
- Top-10 holders 63.79% across 1,157 holders (coingecko-onchain).
- Mint authority revoked; freeze authority revoked (solana-rpc).
- 30d drawdown -34.98%; daily volatility 11.68%.

## Pools (deepest first)

| Pool | DEX | Reserve | 24h volume |
| --- | --- | --- | --- |
| CATCOIN / SOL | pumpswap | $78,925 | $704.26 |
| CATCOIN / SOL | meteora | $245.48 | $0.000000 |
| CATCOIN / SOL | meteora-damm-v2 | $6.61 | $0.000000 |
| CATCOIN / USDC | meteora-damm-v2 | $2.85 | $0.000000 |
| CATCOIN / ATTN | meteora-damm-v2 | $0.000000 | $0.000000 |

## Components

| Component | Score | Weight |
| --- | --- | --- |
| depth | 10.0 | 30% |
| turnover | 0.0 | 18% |
| concentration | 43.7 | 20% |
| authority | 100.0 | 16% |
| drawdown | 56.3 | 16% |

## Sources

- market: `https://pro-api.coingecko.com/api/v3/coins/catcoin-6?community_data=false&developer_data=false&localization=false&market_data=true&sparkline=false&tickers=false`
- token_info: `https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/9i3NFMa9pqR3suCUhyX3nQE1dy6i5wXafDtppUxYpump/info`
- chart: `https://pro-api.coingecko.com/api/v3/coins/catcoin-6/market_chart?days=30&interval=daily&vs_currency=usd`
- mint: `https://api.mainnet-beta.solana.com`
- holders_rpc: `unavailable (429)`
- pools: `https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/9i3NFMa9pqR3suCUhyX3nQE1dy6i5wXafDtppUxYpump/pools?page=1`

_Data: [CoinGecko API](https://www.coingecko.com/en/api). Model: 10% ADV tranching, square-root market impact, 30 bps spread assumption, sigma*sqrt(days) timing risk._
```

## Same token, five times the size, pasted as a mint address

```
$ python app.py check DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263 --size 25000
# Bonk (BONK) - exit check

**Exits work, but size down.**  ·  Exit score **54.0/100**  ·  confidence **100%**  ·  as of 2026-12-08T06:25:00+00:00

## The exit

- **$25,000** is **3.52%** of the **$710,658** of pool liquidity across 16 pools -> **7.04%** price impact if sold in one go.
- At 10% of daily volume (**$2.04M**/day) the exit takes **18 minutes**.
- Cost: **263 bps** (**$658.66**) = spread 30 + tranche impact 173 + timing risk 61 bps.

## The token

- 24h volume $20.43M against a $171.44M market cap (turnover 11.92%).
- Top-10 holders 41.05% across 1,015,276 holders (coingecko-onchain).
- Mint authority revoked; freeze authority revoked (solana-rpc).
- 30d drawdown -39.71%; daily volatility 5.47%.

## Pools (deepest first)

| Pool | DEX | Reserve | 24h volume |
| --- | --- | --- | --- |
| Bonk / SOL | orca | $188,106 | $410,572 |
| Bonk / USDC | meteora | $187,227 | $187,330 |
| Bonk / SOL | orca | $80,778 | $542.34 |
| Bonk / USDC | zerofi | $62,110 | $165,537 |
| Bonk / SOL | orca | $48,586 | $6,469 |

## Components

| Component | Score | Weight |
| --- | --- | --- |
| depth | 22.7 | 30% |
| turnover | 88.8 | 18% |
| concentration | 81.6 | 20% |
| authority | 100.0 | 16% |
| drawdown | 50.4 | 16% |

## Sources

- token_info: `https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/info`
- market: `https://pro-api.coingecko.com/api/v3/coins/bonk?community_data=false&developer_data=false&localization=false&market_data=true&sparkline=false&tickers=false`
- chart: `https://pro-api.coingecko.com/api/v3/coins/bonk/market_chart?days=30&interval=daily&vs_currency=usd`
- mint: `https://api.mainnet-beta.solana.com`
- holders_rpc: `unavailable (429)`
- pools: `https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/pools?page=1`

_Data: [CoinGecko API](https://www.coingecko.com/en/api). Model: 10% ADV tranching, square-root market impact, 30 bps spread assumption, sigma*sqrt(days) timing risk._
```

At $25,000 the depth component falls from 57.9 to 22.7 and the verdict moves to
"Exits work, but size down." Same token, same day, same data: the size is what the
score is about.

## Machine-readable output (`--json`)

The same report is available as JSON for an agent or a notebook. Trimmed to the
fields that matter here:

```json
{
  "token": {
    "id": "bonk",
    "symbol": "BONK",
    "name": "Bonk",
    "mint": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    "via": "search"
  },
  "as_of": "2026-12-08T06:25:01+00:00",
  "score": 71.4,
  "confidence": 1.0,
  "verdict": "You can get out.",
  "missing": [],
  "components": {
    "depth": 57.6,
    "turnover": 88.8,
    "concentration": 81.6,
    "authority": 100.0,
    "drawdown": 50.4
  },
  "weights": {
    "depth": 0.3,
    "turnover": 0.18,
    "concentration": 0.2,
    "authority": 0.16,
    "drawdown": 0.16
  },
  "plan": {
    "position_usd": 5000.0,
    "pool_share": 0.007035737259105116,
    "immediate_impact_pct": 0.014071474518210232,
    "days_to_exit": 0.002447140181439783,
    "cost_breakdown_bps": {
      "spread": 30.0,
      "tranche_impact": 172.96380616586575,
      "timing_risk": 27.057312504487953
    },
    "cost_bps": 230.0211186703537,
    "cost_usd": 115.01055933517685
  },
  "sources": {
    "market": "https://pro-api.coingecko.com/api/v3/coins/bonk?community_data=false&developer_data=false&localization=false&market_data=true&sparkline=false&tickers=false",
    "token_info": "https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/info",
    "chart": "https://pro-api.coingecko.com/api/v3/coins/bonk/market_chart?days=30&interval=daily&vs_currency=usd",
    "mint": "https://api.mainnet-beta.solana.com",
    "holders_rpc": "unavailable (429)",
    "pools": "https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/pools?page=1"
  }
}
```

## Non-Solana input is refused, not guessed

```
$ python app.py check soil --size 1000
error: Soil (SOIL) has no Solana mint on record, and DepthCheck only scores SPL tokens. Try a Solana token ticker or paste the mint address.
```

## Terminal captures

Recorded from the same build (`docs/images/`):

| Call | Capture |
| --- | --- |
| `python app.py check BONK --size 5000` | ![BONK $5,000](docs/images/cli-bonk.png) |
| `python app.py check catcoin-6 --size 5000` | ![CAT $5,000](docs/images/cli-cat.png) |
| `python app.py check DezXAZ8...B263 --size 25000` | ![BONK $25,000](docs/images/cli-mint-25k.png) |

The web UI is the same report rendered as HTML and is exercised by the HTTP tests;
the captures above are the terminal memo.

## What is not in these samples

- The 20-pool page is a lower bound on liquidity, so all impact numbers are the
  pessimistic case.
