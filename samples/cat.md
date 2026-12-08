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
