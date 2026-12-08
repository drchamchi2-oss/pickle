# Sample outputs (2026-12-08, public endpoints, no API key)

Both runs below are real output from `python app.py check <token> --size 5000`.
Public endpoints were rate limited at the time, so the RPC holder list came back
`unavailable` and the holder distribution fell back to CoinGecko's on-chain record.

## BONK — liquid

```
# Bonk (BONK) - exit check

**You can get out.**  ·  Exit score **71.6/100**  ·  as of 2026-12-08T04:38:46+00:00

- Position **$5,000** is **0.70%** of the $714,813 across the 20 deepest pools, roughly **1.40%** of price impact in one go.
- Spread over time: about **3 minutes** to exit at 10% of daily volume ($2.12M/day), costing **203 bps** ($101.28).
- 24h volume $21.18M against a $169.05M market cap (turnover 12.53%).
- Top-10 holders 41.05% across 1015274 holders.
- Mint authority revoked; freeze authority revoked.
- 30d drawdown -39.71%.

## Pools (deepest first)

| Pool | DEX | Reserve | 24h volume |
| --- | --- | --- | --- |
| Bonk / USDC | meteora | $187,514 | $207,400 |
| Bonk / SOL | orca | $186,627 | $428,718 |
| Bonk / SOL | orca | $80,472 | $688.27 |
| Bonk / USDC | zerofi | $61,623 | $174,284 |
| Bonk / SOL | orca | $48,103 | $7,006 |

## Components

| Component | Score | Weight |
| --- | --- | --- |
| depth | 50.6 | 30% |
| turnover | 89.9 | 18% |
| concentration | 81.6 | 20% |
| authority | 100.0 | 16% |
| drawdown | 50.4 | 16% |
```

## CAT (catcoin-6) — thin

```
# Catcoin (CAT) - exit check

**The door is narrower than it looks.**  ·  Exit score **15.6/100**  ·  as of 2026-12-08T04:44:03+00:00

- Position **$5,000** is **5.68%** of the $88,099 across the 12 deepest pools, roughly **11.35%** of price impact in one go.
- Spread over time: about **92.08 days** to exit at 10% of daily volume ($54.30/day), costing **188 bps** ($94.06).
- 24h volume $543.01 against a $1.45M market cap (turnover 0.04%).
- Top-10 holders 63.80% across 1157 holders.
- Mint authority revoked; freeze authority revoked.
- 30d drawdown n/a.

## Pools (deepest first)

| Pool | DEX | Reserve | 24h volume |
| --- | --- | --- | --- |
| CATCOIN / SOL | pumpswap | $78,395 | $562.94 |
| CAT / CATCOIN | pump-fun | $1,983 | $0.0000 |
| NAT / CATCOIN | pump-fun | $1,864 | $0.0000 |
| CAT6 / CATCOIN | pump-fun | $1,447 | $0.0000 |
| CAT / CATCOIN | pump-fun | $1,407 | $0.0000 |

## Components

| Component | Score | Weight |
| --- | --- | --- |
| depth | 12.3 | 30% |
| turnover | 0.0 | 18% |
| concentration | 43.7 | 20% |
| authority | 100.0 | 16% |
| drawdown | 50.0 | 16% |
```

## Non-Solana input is refused, not guessed

```
$ python app.py check soil --size 1000
error: Soil (SOIL) has no Solana mint on record, and DepthCheck only scores SPL tokens.
Try a Solana token ticker or paste the mint address.
```
