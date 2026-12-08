# Long Tail submission - prepared answers

Track: **Long Tail: AI Agents with Coingecko Data**
Listing: https://earn.superteam.fun/listing/long-tail-ai-agents-with-coingecko-data
Deadline: **2026-12-15 23:59 UTC → 2026-12-16 08:59 KST**
Cash prizes in this track: $3,000 / $2,000 / $1,250 USDC (4th–5th are API plans only)

---

## Form fields (from the listing's eligibility questions)

**Public GitHub repository**
`https://github.com/<account>/depthcheck` — *to be pushed; the connected GitHub token in
this workspace is currently invalid, so the repo does not exist yet. `.env` and
`.cache/` are git-ignored; the API key must not be committed.*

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
from `platforms.solana`; pool reserves, holder distribution and the authority flags
from the on-chain endpoints (`/onchain/networks/solana/tokens/{mint}/info` and
`/pools`). The key is sent as `x-cg-pro-api-key` (pro) or `x-cg-demo-api-key` (demo) in
a header — never in a URL — and the app detects which host the key belongs to,
falling back from `pro-api` to `api` on a 401/10010 answer. Every figure in the UI is
printed next to the URL of the call it came from. 24h volume and market cap set the
days-to-exit leg; pools set the one-shot impact leg; holders set concentration.

**How does your project use Solana?**
`getAccountInfo` on the mint (jsonParsed) reads the mint authority, freeze authority,
decimals and supply straight from mainnet — the two authority flags are the difference
between a token that can be inflated or frozen under you and one that cannot.
`getTokenLargestAccounts` gives holder concentration when the on-chain distribution is
missing. The mint address is also the key that links a CoinGecko coin to its Solana
pools and holders.

**Anything else / what was built during the hackathon**
Built from scratch in this window: the data layer (cached, retrying, plan-aware client
for both APIs), the exit model (spread + square-root impact + timing risk), the
five-component score with confidence/`missing` reporting, the CLI (memo, `--json`,
`doctor`), the web UI, and 172 offline tests against real recorded API payloads.

---

## Before submitting (owner: user)

1. **~~Coingecko Analyst key~~ — done 2026-12-08.** Analyst key received, verified
   against `pro-api.coingecko.com` with the `x-cg-pro-api-key` header, and wired into
   `.env` (git-ignored). Valid until 2026-12-31.
2. Push the repo to the user's GitHub and make it public (token currently invalid).
   Check that `.env` is not in the commit.
3. Record the 3-minute demo video and upload to YouTube/Loom/X as unlisted-but-linkable.
4. Submit on Earn with the repo link, video link, pitch and the answers above.

## Honest gaps

- No screenshots yet: the local screenshot tool has no browser binary in this
  workspace (`libnspr4.so` missing) and loopback pages cannot be opened in the
  hosted browser. The HTTP endpoints themselves are covered by tests.
- The pool liquidity figure sums the first page of pools per token (20), so it is a
  lower bound; the impact figure is the pessimistic case.
- `getTokenLargestAccounts` is refused by the public Solana RPC (429), so on this
  setup the holder leg comes from Coingecko's on-chain distribution, and the report
  labels the source. A keyed RPC makes the RPC path work.
- The timing-risk term is a one-sigma approximation, not a simulation of the exit
  path; it is labelled as such in the memo.
