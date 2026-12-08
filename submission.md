# Long Tail submission - prepared answers

Track: **Long Tail: AI Agents with Coingecko Data**
Listing: https://earn.superteam.fun/listing/long-tail-ai-agents-with-coingecko-data
Deadline: **2026-12-15 23:59 UTC → 2026-12-16 08:59 KST**
Cash prizes in this track: $3,000 / $2,000 / $1,250 USDC (4th–5th are API plans only)

---

## Form fields (from the listing's eligibility questions)

**Public GitHub repository**
`https://github.com/<account>/depthcheck` — *to be pushed; the connected GitHub token in
this workspace is currently invalid, so the repo does not exist yet.*

**Demo video (≤3 min, YouTube/Loom/X)**
Script and shot list in `DEMO.md`. Record once the repo is public.

**Project name and one-line pitch**
DepthCheck — before you size a Solana position, it tells you how long the exit takes,
how much of the pool you are, and what getting out costs.

**What real problem does it solve, and who has it?**
Anyone holding a thin Solana token has a number in their portfolio that is not real:
the price is the last trade, not what their size would fetch. DepthCheck prices the
exit instead — pool depth, holder concentration, live mint authority, drawdown — and
returns one score plus the arithmetic behind it. The user is a trader, a small fund,
or an agent sizing a position from a signal.

**How does your project use the Coingecko API?**
Price, market cap, 24h volume and 30-day history from `/coins/{id}` and
`/coins/{id}/market_chart`; ticker resolution via `/search`; the Solana mint address
from `platforms.solana`; pool reserves and holder distribution from the on-chain
records behind CoinGecko's on-chain endpoints. Volume and market cap set the
days-to-exit leg; pools set the one-shot impact leg; holders set concentration.
Every figure in the UI is printed next to the URL of the call it came from.

**How does your project use Solana?**
`getAccountInfo` on the mint (jsonParsed) reads the mint authority, freeze authority,
decimals and supply straight from mainnet — the two authority flags are the difference
between a token that can be inflated or frozen under you and one that cannot. The mint
address is also the key that links a CoinGecko coin to its Solana pools and holders.

**Anything else / what was built during the hackathon**
Built from scratch in this window: the data layer (cached, retrying client for both
APIs), the exit model, the scoring, the CLI, and the web UI.

---

## Before submitting (owner: user)

1. **Coingecko Analyst key — form closes 2026-12-12 23:59 UTC (12/13 08:59 KST).**
   https://tally.so/r/4arjxO — needs the user's name and email; the key arrives by email.
2. Push the repo to the user's GitHub and make it public (token currently invalid).
3. Record the 3-minute demo video and upload to YouTube/Loom/X as unlisted-but-linkable.
4. Submit on Earn with the repo link, video link, pitch and the answers above.

## Honest gaps

- No screenshots yet: the local screenshot tool has no browser binary in this
  workspace (`libnspr4.so` missing) and loopback pages cannot be opened in the
  hosted browser.
- The pool liquidity figure sums the first page of pools per token, so it is a lower
  bound; the impact figure is the pessimistic case.
- Holder data comes from Coingecko's on-chain records via the public GeckoTerminal
  endpoint; with the Analyst key both move to `api.coingecko.com/api/v3/onchain`.
