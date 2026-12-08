# Demo video script (≤ 3 minutes)

Target: 2:40. Screen recording over the web UI, terminal for one beat.
No slides — the listing disqualifies concept videos without a working build.

| Time | Shot | Say |
| --- | --- | --- |
| 0:00–0:15 | Terminal: `python app.py check BONK --size 5000` finishes | "Every portfolio has a number that isn't real: the price. This is what $5,000 of BONK actually costs to sell." |
| 0:15–0:35 | UI, BONK result: score 71.6, "3 minutes", 1.40% impact | "DepthCheck asks one question — can you get out — and answers it with three numbers: your size as a share of the deepest pools, how long the exit takes at ten percent of daily volume, and what that costs." |
| 0:35–0:55 | Scroll to components + pools table | "Five components, weighted geometrically: depth, turnover, holder concentration, mint authority, drawdown. Weak anywhere drags the whole score down." |
| 0:55–1:15 | Point at the source lines | "Every figure links to the exact API call behind it — CoinGecko for price, volume and history; the on-chain token record for pools and holders; Solana mainnet for the mint itself." |
| 1:15–1:40 | Type `catcoin-6`, size 5000, run | "Same five thousand dollars, a different token." |
| 1:40–2:00 | CAT result: 15.6, 92 days, 11.35% impact, top-10 63.8% | "Ninety-two days to get out. Eleven percent of price impact in a single sale. Top ten wallets hold sixty-four percent. The price chart looked fine — the exit is what's broken." |
| 2:00–2:20 | Terminal: `python app.py check DezXAZ8…B263` | "It also takes a mint address directly, so an agent can check a token the moment a signal names it — no ticker ambiguity." |
| 2:20–2:40 | README section "How CoinGecko API is used" | "Under the hood: CoinGecko for markets and on-chain records, Solana RPC for the mint authority, a cache and a retry budget so the public rate limits degrade to a stated 'n/a' instead of a made-up number. Copy the repo, add a key, run it." |

Recording notes:
- Run the checks once before recording so the cache makes the on-screen run fast.
- Show the real elapsed time if it is slow; the rate-limit handling is a feature.
- Do not claim returns or accuracy beyond what the two examples show.

## Thumbnail / README image

Take a full-page screenshot of the CAT result (worst case) and one of BONK; put them
side by side under the README lede.
