# Demo video script (≤ 3 minutes)

Target: 2:40. Screen recording over the web UI, terminal for two beats.
No slides — the listing disqualifies concept videos without a working build.

| Time | Shot | Say |
| --- | --- | --- |
| 0:00–0:15 | Terminal: `python app.py check BONK --size 5000` finishing | "Every portfolio has a number that isn't real: the price. This is what $5,000 of BONK actually costs to sell." |
| 0:15–0:35 | UI, BONK result: score 71.4, "4 minutes", 1.41% impact | "DepthCheck asks one question — can you get out — and answers it with three numbers: your size as a share of the deepest pools, how long the exit takes at ten percent of daily volume, and what that costs." |
| 0:35–0:55 | Scroll to components + pools table | "Five components, weighted geometrically: depth, turnover, holder concentration, mint authority, drawdown. Weak anywhere drags the whole score down. Anything we couldn't measure is listed, and the confidence line says how much of the model was backed by data." |
| 0:55–1:15 | Point at the source lines | "Every figure links to the exact API call behind it. The API key never rides in a URL — it goes in a header — so this panel is safe to show. CoinGecko for price, volume and history; the on-chain token record for pools and holders; Solana mainnet for the mint itself." |
| 1:15–1:40 | Type `catcoin-6`, size 5000, run | "Same five thousand dollars, a different token." |
| 1:40–2:00 | CAT result: 14.9, 73 days, 12.63% impact, cost 10,368 bps | "Seventy-three days to get out. Twelve and a half percent of price impact in a single sale. And the line most dashboards never show: one sigma of drift over those 73 days is about a hundred percent — the exit costs more than the position. The price chart looked fine; the exit is what's broken." |
| 2:00–2:20 | Terminal: `python app.py doctor`, then `check DezXAZ8…B263 --size 25000` | "`doctor` tells you which CoinGecko API your key belongs to, so a demo key and a pro key both just work. And a mint address can be checked directly, so an agent can size a token the moment a signal names it." |
| 2:20–2:40 | README section "How the exit cost is built", then the test command | "Under the hood: three cost terms — spread, square-root impact, and timing risk — a cache and a retry budget so rate limits degrade to a stated 'n/a' instead of a made-up number, and 172 offline tests. Copy the repo, add a key, run it." |

Recording notes:
- Run both checks once before recording so the cache makes the on-screen run fast.
- Show the real elapsed time if it is slow; the rate-limit handling is a feature.
- Do not claim returns or accuracy beyond what the examples show.
- The holder leg shows `coingecko-onchain` on the public RPC because it 429s
  `getTokenLargestAccounts`; that is real and worth saying out loud if asked.

## Thumbnail / README image

Take a full-page screenshot of the CAT result (worst case) and one of BONK; put them
side by side under the README lede. The numbers to keep legible: 71.4 vs 14.9,
4 minutes vs 73 days.
