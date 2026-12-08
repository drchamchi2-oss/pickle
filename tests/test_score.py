"""The exit model: formulas, floors, confidence and the verdict gates."""
from __future__ import annotations

import math
import unittest

from depthcheck import data, score
from support import OfflineCase, fixture

MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"


class LogScaleTest(unittest.TestCase):
    def test_endpoints(self):
        self.assertAlmostEqual(score._log_scale(0.001, 0.001, 0.10), 100.0)
        self.assertAlmostEqual(score._log_scale(0.10, 0.001, 0.10), 0.0)

    def test_monotonic_in_the_middle(self):
        mid = score._log_scale(math.sqrt(0.001 * 0.10), 0.001, 0.10)
        self.assertAlmostEqual(mid, 50.0, places=6)

    def test_clamps_outside_the_range(self):
        self.assertEqual(score._log_scale(1e9, 0.001, 0.10), 0.0)
        self.assertEqual(score._log_scale(1e-12, 0.001, 0.10), 100.0)

    def test_reversed_bounds_score_the_other_way(self):
        self.assertAlmostEqual(score._log_scale(0.20, 0.20, 0.002), 100.0)
        self.assertAlmostEqual(score._log_scale(0.002, 0.20, 0.002), 0.0)

    def test_missing_or_nonpositive_is_zero(self):
        for value in (None, 0, -1):
            self.assertEqual(score._log_scale(value, 0.001, 0.10), 0.0)


class SeriesTest(unittest.TestCase):
    def test_price_series_drops_empty_points(self):
        chart = {"prices": [[1, 2.0], [2, 0], [3, 3.0]]}
        self.assertEqual(score.price_series(chart), [2.0, 3.0])

    def test_price_series_of_none(self):
        self.assertEqual(score.price_series(None), [])

    def test_volatility_of_a_flat_series_is_zero(self):
        self.assertEqual(score.daily_volatility([1.0] * 10), 0.0)

    def test_volatility_needs_three_points(self):
        self.assertIsNone(score.daily_volatility([1.0, 2.0]))

    def test_volatility_of_a_doubling_series(self):
        # Alternating doubling/halving: every daily return is +/- ln2, so the
        # dispersion of the returns is ln2.
        prices = [1.0, 2.0, 1.0, 2.0, 1.0]
        sigma = score.daily_volatility(prices)
        self.assertAlmostEqual(sigma, math.log(2), places=9)

    def test_volatility_skips_nonpositive_prices(self):
        prices = [1.0, 0.0, 2.0, 2.0, 2.0]
        self.assertIsNotNone(score.daily_volatility(prices))

    def test_max_drawdown(self):
        self.assertAlmostEqual(score.max_drawdown([100, 50, 75]), -0.5)
        self.assertEqual(score.max_drawdown([1, 2, 3]), 0.0)
        self.assertEqual(score.max_drawdown([]), 0.0)


class ExitPlanTest(unittest.TestCase):
    def plan(self, **kwargs):
        base = dict(position_usd=5000.0, adv_usd=2_000_000.0, liquidity_usd=700_000.0, sigma_daily=0.05)
        base.update(kwargs)
        return score.exit_plan(**base)

    def test_immediate_impact_is_twice_the_pool_share(self):
        p = self.plan()
        self.assertAlmostEqual(p["pool_share"], 5000 / 700_000)
        self.assertAlmostEqual(p["immediate_impact_pct"], 2 * 5000 / 700_000)

    def test_days_at_ten_percent_of_volume(self):
        p = self.plan()
        self.assertAlmostEqual(p["daily_capacity_usd"], 200_000)
        self.assertAlmostEqual(p["days_to_exit"], 0.025)
        self.assertAlmostEqual(p["participation"], 0.10)

    def test_cost_has_three_parts_that_add_up(self):
        p = self.plan()
        b = p["cost_breakdown_bps"]
        expected_tranche = 0.05 * math.sqrt(0.10) * 10_000
        expected_timing = 0.05 * math.sqrt(0.025) * 10_000
        self.assertAlmostEqual(b["tranche_impact"], expected_tranche)
        self.assertAlmostEqual(b["timing_risk"], expected_timing)
        self.assertAlmostEqual(p["cost_bps"], 30 + expected_tranche + expected_timing)
        self.assertAlmostEqual(p["cost_usd"], 5000 * p["cost_bps"] / 10_000)

    def test_long_exit_costs_more_than_the_position(self):
        p = self.plan(position_usd=5000, adv_usd=500.0, sigma_daily=0.12)
        self.assertGreater(p["days_to_exit"], 50)
        self.assertGreater(p["timing_risk_bps"], 5_000)

    def test_no_volume_means_no_time_and_no_cost(self):
        p = self.plan(adv_usd=None)
        self.assertIsNone(p["days_to_exit"])
        self.assertIsNone(p["tranche_impact_bps"])
        self.assertIsNone(p["timing_risk_bps"])
        self.assertIsNone(p["cost_bps"])
        self.assertIsNone(p["cost_usd"])
        self.assertIsNotNone(p["immediate_impact_pct"])

    def test_zero_volume_is_treated_as_missing(self):
        p = self.plan(adv_usd=0)
        self.assertIsNone(p["days_to_exit"])
        self.assertIsNone(p["cost_bps"])

    def test_no_liquidity_leaves_the_share_unmeasured(self):
        p = self.plan(liquidity_usd=None)
        self.assertIsNone(p["pool_share"])
        self.assertIsNone(p["immediate_impact_pct"])
        self.assertIsNone(p["liquidity_1pct_usd"])
        self.assertIsNotNone(p["cost_bps"])

    def test_zero_position(self):
        p = self.plan(position_usd=0.0)
        self.assertEqual(p["pool_share"], 0.0)
        self.assertEqual(p["days_to_exit"], 0.0)
        self.assertAlmostEqual(p["cost_bps"], 0.0)
        self.assertAlmostEqual(p["cost_usd"], 0.0)
        self.assertEqual(p["cost_breakdown_bps"]["spread"], 0.0)

    def test_missing_volatility_falls_back_and_says_so(self):
        p = self.plan(sigma_daily=None)
        self.assertIsNone(p["sigma_daily"])
        self.assertEqual(p["sigma_assumed"], 0.05)
        self.assertAlmostEqual(p["tranche_impact_bps"], 0.05 * math.sqrt(0.10) * 10_000)

    def test_liquidity_one_percent_is_reported(self):
        self.assertAlmostEqual(self.plan()["liquidity_1pct_usd"], 7_000)


class CombineTest(unittest.TestCase):
    def test_all_measured_is_a_full_confidence_geometric_mean(self):
        parts = {k: 100.0 for k in score.WEIGHTS}
        value, confidence = score.combine(parts)
        self.assertAlmostEqual(value, 100.0)
        self.assertEqual(confidence, 1.0)

    def test_all_fifty_is_fifty(self):
        parts = {k: 50.0 for k in score.WEIGHTS}
        value, confidence = score.combine(parts)
        self.assertAlmostEqual(value, 50.0)
        self.assertEqual(confidence, 1.0)

    def test_missing_component_is_dropped_not_averaged_in(self):
        parts = {k: 100.0 for k in score.WEIGHTS}
        parts["drawdown"] = None
        value, confidence = score.combine(parts)
        self.assertAlmostEqual(value, 100.0)
        self.assertAlmostEqual(confidence, 1 - score.WEIGHTS["drawdown"])

    def test_weak_component_drags_the_score_down(self):
        parts = {k: 100.0 for k in score.WEIGHTS}
        parts["depth"] = 1.0
        value, _ = score.combine(parts)
        self.assertLess(value, 60)

    def test_nothing_measured_is_an_error(self):
        with self.assertRaises(score.InsufficientData):
            score.combine({k: None for k in score.WEIGHTS})

    def test_zero_component_is_floored_not_fatal(self):
        parts = {k: 100.0 for k in score.WEIGHTS}
        parts["turnover"] = 0.0
        value, _ = score.combine(parts)
        self.assertGreater(value, 0)
        self.assertLess(value, 100)

    def test_custom_weights(self):
        value, confidence = score.combine({"a": 100.0, "b": None}, {"a": 0.5, "b": 0.5})
        self.assertAlmostEqual(value, 100.0)
        self.assertAlmostEqual(confidence, 0.5)


class VerdictTest(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(score.verdict_for(70, 1.0), "You can get out.")
        self.assertEqual(score.verdict_for(69.9, 1.0), "Exits work, but size down.")
        self.assertEqual(score.verdict_for(45, 1.0), "Exits work, but size down.")
        self.assertEqual(score.verdict_for(44.9, 1.0), "The door is narrower than it looks.")

    def test_low_confidence_overrides_the_number(self):
        self.assertEqual(score.verdict_for(95, 0.5), "Not enough data to call it.")


class AnalyseTest(OfflineCase):
    def setUp(self):
        super().setUp()
        self.patch_request(self.router)
        self.info, _ = data.onchain_token_info(MINT)
        self.pools, _ = data.onchain_pools(MINT)
        self.mint = {"mint_authority": None, "freeze_authority": None,
                     "supply_raw": 8799426217692759533, "decimals": 5}
        self.holders = [
            {"address": "1nc1nerator11111111111111111111111111111111", "amount": 1},
            {"address": "A", "amount": 1},
        ]

    @staticmethod
    def router(url, headers=None, data=None, **kwargs):
        if "/info" in url:
            return fixture("cgonchain_info_bonk")
        if "/pools" in url:
            return fixture("cgonchain_pools_bonk")
        raise AssertionError(f"unexpected call {url}")

    def analyse(self, **overrides):
        kwargs = dict(token={"id": "bonk", "symbol": "BONK", "name": "Bonk", "mint": MINT, "via": "search"},
                      market=fixture("cg_coin_bonk"), chart=fixture("cg_chart_bonk"),
                      mint=self.mint, holders=self.holders,
                      onchain={"info": self.info, "pools": self.pools},
                      position_usd=5000.0, sources={"market": "u"})
        kwargs.update(overrides)
        return score.analyse(**kwargs)

    def test_full_report_is_fully_measured(self):
        r = self.analyse()
        self.assertEqual(r["confidence"], 1.0)
        self.assertEqual(r["missing"], [])
        self.assertTrue(40 <= r["score"] <= 90)
        self.assertEqual(set(r["components"]), set(score.WEIGHTS))
        self.assertIsNotNone(r["plan"]["cost_bps"])

    def test_token_payload_is_scrubbed_of_internal_keys(self):
        r = self.analyse(token={"id": "bonk", "symbol": "BONK", "name": "Bonk", "mint": MINT,
                                "via": "search", "_market": {"junk": True}, "_market_url": "u"})
        self.assertNotIn("_market", r["token"])
        self.assertNotIn("_market_url", r["token"])

    def test_missing_chart_lowers_confidence(self):
        r = self.analyse(chart=None)
        self.assertAlmostEqual(r["confidence"], 0.84, places=2)
        self.assertEqual(r["missing"], ["drawdown"])
        self.assertIsNone(r["components"]["drawdown"])

    def test_missing_pools_leaves_depth_unmeasured(self):
        r = self.analyse(onchain={"info": self.info})
        self.assertIsNone(r["components"]["depth"])
        self.assertIn("depth", r["missing"])
        self.assertAlmostEqual(r["confidence"], 0.70, places=2)

    def test_no_market_record_falls_back_to_pool_volume(self):
        r = self.analyse(market=None, chart=None)
        self.assertEqual(r["adv_source"], "pools")
        self.assertIsNotNone(r["adv"])
        self.assertIsNone(r["turnover"])
        self.assertIn("turnover", r["missing"])

    def test_authority_from_onchain_when_the_rpc_is_down(self):
        r = self.analyse(mint=None)
        self.assertEqual(r["authority_source"], "coingecko-onchain")
        self.assertEqual(r["components"]["authority"], 100.0)

    def test_live_mint_authority_costs_points(self):
        r = self.analyse(mint={"mint_authority": "Auth", "freeze_authority": "Auth", "supply_raw": 1})
        self.assertEqual(r["components"]["authority"], 15.0)

    def test_no_authority_data_leaves_it_unmeasured(self):
        info = dict(self.info)
        info["authority_known"] = False
        r = self.analyse(mint=None, onchain={"info": info, "pools": self.pools})
        self.assertIsNone(r["components"]["authority"])
        self.assertIsNone(r["authority_source"])

    def test_holder_distribution_from_rpc_excludes_the_incinerator(self):
        info = {"holders_count": 10}
        holders = [{"address": "1nc1nerator11111111111111111111111111111111", "amount": 5_000_000},
                   {"address": "A", "amount": 4_000_000}, {"address": "B", "amount": 1_000_000}]
        r = self.analyse(onchain={"info": info, "pools": self.pools}, holders=holders,
                         mint={"supply_raw": 6_000_000, "mint_authority": None, "freeze_authority": None})
        self.assertAlmostEqual(r["top10_share"], 5_000_000 / 6_000_000)
        self.assertEqual(r["top10_source"], "solana-rpc")

    def test_sources_are_passed_through_untouched(self):
        sources = {"market": "https://x", "pools": "unavailable (429)"}
        r = self.analyse(sources=sources)
        self.assertEqual(r["sources"], sources)

    def test_everything_missing_refuses_to_score(self):
        with self.assertRaises(score.InsufficientData):
            self.analyse(market=None, chart=None, mint=None, holders=None, onchain={})

    def test_assumptions_are_stated_in_the_report(self):
        r = self.analyse()
        self.assertEqual(r["assumptions"]["tranche_of_adv"], 0.10)
        self.assertEqual(r["assumptions"]["spread_bps"], 30)


if __name__ == "__main__":
    unittest.main()
