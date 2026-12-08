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
