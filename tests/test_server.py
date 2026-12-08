"""The HTTP surface: one page, one JSON endpoint, one memo, honest errors."""
from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

import app
from depthcheck import data, score
from support import OfflineCase


class ServerCase(OfflineCase):
    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def get(self, path):
        url = f"http://127.0.0.1:{self.port}{path}"
        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers.get("Content-Type", ""), exc.read().decode()


class Handlertest(ServerCase):
    def test_index_is_html(self):
        status, ctype, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn("DepthCheck", body)

    def test_health_reports_the_plan(self):
        status, _, body = self.get("/api/health")
        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["plan"], data.active_plan())

    def test_check_returns_json(self):
        report = {"score": 71.5, "verdict": "You can get out.", "token": {"symbol": "BONK"},
                  "confidence": 1.0, "missing": [], "plan": {}, "components": {}, "weights": {},
                  "sources": {}, "as_of": "now"}
        with mock.patch.object(app, "build_report", lambda q, size: report):
            status, ctype, body = self.get("/api/check?q=BONK&size=5000")
        self.assertEqual(status, 200)
        self.assertIn("application/json", ctype)
        self.assertEqual(json.loads(body)["score"], 71.5)

    def test_memo_returns_markdown(self):
        report = {"score": 1, "verdict": "v", "token": {"name": "B", "symbol": "BONK"},
                  "confidence": 1.0, "missing": [], "plan": {"position_usd": 1, "pool_share": None,
                  "immediate_impact_pct": None, "liquidity_usd": None, "days_to_exit": None,
                  "cost_bps": None, "cost_usd": None, "daily_capacity_usd": None},
                  "components": {"depth": None}, "weights": {"depth": 0.3}, "sources": {},
                  "as_of": "now", "adv": None, "market_cap": None, "turnover": None,
                  "top10_share": None, "holder_count": None, "mint_authority": None,
                  "freeze_authority": None, "max_drawdown_30d": None, "sigma_daily": None,
                  "pools": [], "pools_count": 0, "window_days": 30}
        with mock.patch.object(app, "build_report", lambda q, size: report):
            status, ctype, body = self.get("/memo?q=BONK&size=5000")
        self.assertEqual(status, 200)
        self.assertIn("text/markdown", ctype)
        self.assertIn("# B (BONK)", body)

    def test_bad_size_is_a_client_error(self):
        status, _, body = self.get("/api/check?q=BONK&size=abc")
        self.assertEqual(status, 400)
        self.assertIn("error", json.loads(body))

    def test_domain_error_is_reported_as_json(self):
        def refuse(q, size):
            raise data.ResolutionError("no Solana mint")

        with mock.patch.object(app, "build_report", refuse):
            status, _, body = self.get("/api/check?q=soil&size=1000")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["error"], "no Solana mint")

    def test_unexpected_error_does_not_leak_a_traceback(self):
        def boom(q, size):
            raise RuntimeError("secret internals")

        with mock.patch.object(app, "build_report", boom):
            status, _, body = self.get("/api/check?q=BONK&size=5000")
        self.assertEqual(status, 500)
        self.assertIn("unexpected error", json.loads(body)["error"])

    def test_unknown_path_is_404(self):
        status, _, body = self.get("/nope")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
