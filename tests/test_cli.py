"""The command line: exit codes, JSON mode and the doctor."""
from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stdout
from unittest import mock

import app
from depthcheck import data, score
from support import OfflineCase


def run(argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = app.main(argv)
    return code, buf.getvalue()


REPORT = {"score": 71.5, "verdict": "You can get out.", "token": {"name": "Bonk", "symbol": "BONK"},
          "confidence": 1.0, "missing": [], "plan": score.exit_plan(5000, 2_000_000, 700_000, 0.05),
          "components": {"depth": 57.9}, "weights": {"depth": 0.30},
          "sources": {"market": "https://api"}, "as_of": "now", "pools": [], "pools_count": 20,
          "window_days": 30, "adv": 2_000_000.0, "market_cap": 10_000_000.0, "turnover": 0.2,
          "top10_share": 0.4, "holder_count": 1000, "mint_authority": None,
          "freeze_authority": None, "max_drawdown_30d": -0.2, "sigma_daily": 0.05,
          "top10_source": "coingecko-onchain", "authority_source": "solana-rpc"}


class CheckCommandTest(OfflineCase):
    def test_json_mode_is_parseable(self):
        with mock.patch.object(app, "build_report", lambda q, size, days=30: REPORT):
            code, out = run(["check", "BONK", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["score"], 71.5)

    def test_memo_mode(self):
        with mock.patch.object(app, "build_report", lambda q, size, days=30: REPORT):
            code, out = run(["check", "BONK"])
        self.assertEqual(code, 0)
        self.assertIn("# Bonk (BONK)", out)

    def test_size_flag_is_passed_through(self):
        seen = {}

        def fake(q, size, days=30):
            seen["size"] = size
            return REPORT

        with mock.patch.object(app, "build_report", fake):
            run(["check", "BONK", "--size", "25000"])
        self.assertEqual(seen["size"], 25000.0)

    def test_resolution_error_exits_2(self):
        def refuse(q, size, days=30):
            raise data.ResolutionError("no Solana mint")

        with mock.patch.object(app, "build_report", refuse):
            code, out = run(["check", "soil"])
        self.assertEqual(code, 2)
        self.assertIn("error: no Solana mint", out)

    def test_fetch_error_exits_2_without_a_traceback(self):
        def fail(q, size, days=30):
            raise data.FetchError("https://api", 429, "Too Many Requests")

        with mock.patch.object(app, "build_report", fail):
            code, out = run(["check", "BONK"])
        self.assertEqual(code, 2)
        self.assertIn("429", out)
        self.assertNotIn("Traceback", out)

    def test_size_error_exits_2(self):
        code, out = run(["check", "BONK", "--size", "0"])
        self.assertEqual(code, 2)
        self.assertIn("greater than zero", out)


class DoctorTest(OfflineCase):
    def test_healthy_configuration(self):
        self.with_config(api_key="CG-pro-key")
        probe = [{"plan": "pro", "base": "https://pro-api.coingecko.com/api/v3", "ok": True,
                  "status": 200, "seconds": 0.1, "detail": "ok"},
                 {"plan": "demo", "base": "https://api.coingecko.com/api/v3", "ok": False,
                  "status": 400, "seconds": 0.1, "detail": "10010"}]
        with mock.patch.object(data, "probe", lambda: probe):
            code, out = run(["doctor"])
        self.assertEqual(code, 0)
        self.assertIn("pro", out)
        self.assertIn("Requests will go to the pro API.", out)
        self.assertEqual(data.active_plan(), "pro")

    def test_nothing_answers(self):
        self.with_config(api_key="CG-bad")
        probe = [{"plan": "pro", "base": "https://pro-api.coingecko.com/api/v3", "ok": False,
                  "status": 401, "seconds": 0.1, "detail": "bad key"}]
        with mock.patch.object(data, "probe", lambda: probe):
            code, out = run(["doctor"])
        self.assertEqual(code, 1)
        self.assertIn("No endpoint answered", out)

    def test_doctor_never_prints_the_full_key(self):
        self.with_config(api_key="CG-ExampleKeyOnlyForTests012345")
        probe = [{"plan": "pro", "base": "https://pro-api.coingecko.com/api/v3", "ok": True,
                  "status": 200, "seconds": 0.1, "detail": "ok"}]
        with mock.patch.object(data, "probe", lambda: probe):
            _, out = run(["doctor"])
        self.assertNotIn("CG-ExampleKeyOnlyForTests012345", out)
        self.assertIn("CG-Exa", out)


class UsageTest(OfflineCase):
    def test_no_subcommand_prints_help(self):
        code, out = run([])
        self.assertEqual(code, 1)
        self.assertIn("usage", out.lower())


if __name__ == "__main__":
    unittest.main()
