"""Report assembly, memo rendering and input validation."""
from __future__ import annotations

import json
import unittest

import app
from depthcheck import data, score
from support import OfflineCase, fixture

MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
INFO = {
    "holders_count": 1015276,
    "top10_pct": 0.410527,
    "top20_pct": 0.510169,
    "holders_updated": "2026-12-08T06:11:14Z",
    "mint_authority": None,
    "freeze_authority": None,
    "authority_known": True,
    "coingecko_coin_id": "bonk",
    "symbol": "Bonk",
    "name": "Bonk",
    "decimals": 5,
}
POOLS = {
    "pools": [
        {"name": "Bonk / SOL", "dex": "orca", "reserve_usd": 188348.0, "price_usd": "0.0000019", "volume_24h": 411341.0},
        {"name": "Bonk / USDC", "dex": "meteora", "reserve_usd": 186915.0, "price_usd": "0.0000019", "volume_24h": 187330.0},
    ],
    "count": 2,
    "total_reserve_usd": 375263.0,
    "total_volume_24h": 20667869.0,
}
MINT_INFO = {"mint_authority": None, "freeze_authority": None,
             "supply_raw": 8799426217692759533, "decimals": 5}


class ReportCase(OfflineCase):
    def setUp(self):
        super().setUp()
        self.chart_error = None
        self.token = {"id": "bonk", "symbol": "BONK", "name": "Bonk", "mint": MINT, "via": "search",
                      "_market": fixture("cg_coin_bonk"),
                      "_market_url": "https://pro-api.coingecko.com/api/v3/coins/bonk"}
        self.patch("resolve_token", lambda query, require_solana=False: dict(self.token))
        self.patch("coin_market", lambda cid: (fixture("cg_coin_bonk"), f"https://api/coins/{cid}"))

        def chart(cid, days=30):
            if self.chart_error:
                raise data.FetchError("u", self.chart_error)
            return fixture("cg_chart_bonk"), f"https://api/coins/{cid}/market_chart"

        self.patch("market_chart", chart)
        self.patch("mint_info", lambda mint: (MINT_INFO, "https://api.mainnet-beta.solana.com"))
        self.patch("largest_accounts", lambda mint, top=10: (_ for _ in ()).throw(data.FetchError("rpc", 429)))
        self.patch("onchain_token_info", lambda mint: (dict(INFO), "https://api/onchain/info"))
        self.patch("onchain_pools", lambda mint, limit=20: (dict(POOLS), "https://api/onchain/pools"))


class BuildReportTest(ReportCase):
    def test_full_report(self):
        r = app.build_report("BONK", 5000)
        self.assertEqual(r["token"]["symbol"], "BONK")
        self.assertEqual(r["token"]["mint"], MINT)
        self.assertNotIn("_market", r["token"])
        self.assertEqual(r["confidence"], 1.0)
        self.assertEqual(r["data_plan"], "public")
        self.assertEqual(r["window_days"], 30)
        self.assertTrue(0 <= r["score"] <= 100)
        self.assertIn(r["verdict"], ("You can get out.", "Exits work, but size down.",
                                     "The door is narrower than it looks."))

    def test_every_source_is_recorded(self):
        r = app.build_report("BONK", 5000)
        self.assertEqual(set(r["sources"]), {"market", "chart", "mint", "holders_rpc", "token_info", "pools"})
        self.assertIn("unavailable (429)", r["sources"]["holders_rpc"])

    def test_holder_leg_falls_back_to_the_onchain_record(self):
        r = app.build_report("BONK", 5000)
        self.assertAlmostEqual(r["top10_share"], 0.410527)
        self.assertEqual(r["top10_source"], "coingecko-onchain")

    def test_chart_failure_degrades_instead_of_crashing(self):
        self.chart_error = 429
        r = app.build_report("BONK", 5000)
        self.assertIn("unavailable (429)", r["sources"]["chart"])
        self.assertEqual(r["missing"], ["drawdown"])
        self.assertAlmostEqual(r["confidence"], 0.84, places=2)

    def test_mint_only_query_learns_its_coingecko_id_from_the_chain(self):
        self.token = {"id": None, "symbol": "", "name": "", "mint": MINT, "via": "mint"}
        calls = []
        self.patch("coin_market", lambda cid: (calls.append(cid) or fixture("cg_coin_bonk"), "u"))
        r = app.build_report(MINT, 5000)
        self.assertEqual(calls, ["bonk"])
        self.assertEqual(r["token"]["name"], "Bonk")
        self.assertEqual(r["token"]["symbol"], "BONK")

    def test_non_solana_is_refused_with_the_reason(self):
        def refuse(query, require_solana=False):
            raise data.ResolutionError("Soil (SOIL) has no Solana mint on record")

        self.patch("resolve_token", refuse)
        with self.assertRaises(data.ResolutionError):
            app.build_report("soil", 1000)

    def test_size_is_validated(self):
        for bad in (0, -1, float("nan"), "abc"):
            with self.assertRaises(app.DepthCheckError):
                app.build_report("BONK", bad)

    def test_history_window_is_clamped(self):
        self.assertEqual(app.build_report("BONK", 5000, days=1)["window_days"], 2)
        self.assertEqual(app.build_report("BONK", 5000, days=5000)["window_days"], 365)

    def test_report_never_carries_the_api_key(self):
        self.with_config(api_key="CG-super-secret")
        self.patch("onchain_token_info", lambda mint: (dict(INFO), "https://pro-api.coingecko.com/api/v3/onchain/x"))
        r = app.build_report("BONK", 5000)
        self.assertNotIn("CG-super-secret", json.dumps(r))

    def test_pools_unavailable_leaves_depth_out(self):
        self.patch("onchain_pools", lambda mint, limit=20: (_ for _ in ()).throw(data.FetchError("u", 502)))
        r = app.build_report("BONK", 5000)
        self.assertIsNone(r["components"]["depth"])
        self.assertIn("depth", r["missing"])
        self.assertIn("unavailable (502)", r["sources"]["pools"])


class UiContractTest(ReportCase):
    def test_ui_only_reads_plan_fields_the_report_has(self):
        import re
        report = app.build_report("BONK", 5000)
        used = set(re.findall(r"\bp\.([a-z_]+)", app.UI))
        self.assertTrue(used, "the UI should read the plan")
        self.assertEqual(used - set(report["plan"]), set())

    def test_ui_escapes_api_text(self):
        self.assertIn("const esc=", app.UI)
        self.assertIn("esc(d.token.name)", app.UI)
        self.assertIn("d.confidence", app.UI)
        self.assertIn("d.missing", app.UI)


class FormatTest(unittest.TestCase):
    def test_missing_values(self):
        self.assertEqual(app._fmt(None), "n/a")
        self.assertEqual(app._fmt(None, "days"), "n/a")

    def test_usd_scale(self):
        self.assertEqual(app._fmt(1_500_000_000), "$1.50B")
        self.assertEqual(app._fmt(1_500_000), "$1.50M")
        self.assertEqual(app._fmt(5000), "$5,000")
        self.assertEqual(app._fmt(12.3456), "$12.35")
        self.assertEqual(app._fmt(0.0000019), "$0.000002")

    def test_days(self):
        self.assertEqual(app._fmt(0.000001, "days"), "<1 minute")
        self.assertEqual(app._fmt(0.0020833, "days"), "3 minutes")
        self.assertEqual(app._fmt(0.5, "days"), "12.0 hours")
        self.assertEqual(app._fmt(3, "days"), "3.00 days")

    def test_pct_bps_count(self):
        self.assertEqual(app._fmt(0.1234, "pct"), "12.34%")
        self.assertEqual(app._fmt(230.4, "bps"), "230 bps")
        self.assertEqual(app._fmt(1015276, "count"), "1,015,276")


class ParseSizeTest(unittest.TestCase):
    def test_accepts_common_input(self):
        self.assertEqual(app.parse_size("5,000"), 5000.0)
        self.assertEqual(app.parse_size("$1200"), 1200.0)
        self.assertEqual(app.parse_size(250), 250.0)

    def test_rejects_nonsense(self):
        for bad in ("", "abc", None, 0, -5, float("inf"), float("nan"), 1e12):
            with self.assertRaises(app.DepthCheckError):
                app.parse_size(bad)


class MemoTest(ReportCase):
    def test_memo_contains_the_answers_and_the_sources(self):
        memo = app.render_memo(app.build_report("BONK", 5000))
        self.assertIn("# Bonk (BONK) - exit check", memo)
        self.assertIn("Exit score **", memo)
        self.assertIn("confidence **100%**", memo)
        self.assertIn("## The exit", memo)
        self.assertIn("Cost:", memo)
        self.assertIn("timing risk", memo)
        self.assertIn("| depth |", memo)
        self.assertIn("## Sources", memo)
        self.assertIn("https://api/onchain/pools", memo)
        self.assertNotIn("None", memo)
        self.assertNotIn("undefined", memo)

    def test_memo_names_what_is_missing(self):
        self.chart_error = 429
        memo = app.render_memo(app.build_report("BONK", 5000))
        self.assertIn("Not measured: drawdown", memo)

    def test_memo_flags_an_exit_that_costs_more_than_the_position(self):
        r = app.build_report("BONK", 5000)
        r["plan"].update({"days_to_exit": 73.0, "cost_bps": 12_000.0,
                          "cost_breakdown_bps": {"spread": 30.0, "tranche_impact": 370.0, "timing_risk": 11_600.0}})
        memo = app.render_memo(r)
        self.assertIn("the exit is the loss", memo)

    def test_pipe_in_a_pool_name_does_not_break_the_table(self):
        r = app.build_report("BONK", 5000)
        r["pools"][0]["name"] = "Bonk | SOL"
        memo = app.render_memo(r)
        self.assertIn("Bonk \\| SOL", memo)

    def test_memo_without_pools_or_volume(self):
        self.patch("onchain_pools", lambda mint, limit=20: (_ for _ in ()).throw(data.FetchError("u", 429)))
        self.chart_error = 429
        memo = app.render_memo(app.build_report("BONK", 5000))
        self.assertIn("not measured", memo)
        self.assertIn("n/a", memo)


if __name__ == "__main__":
    unittest.main()
