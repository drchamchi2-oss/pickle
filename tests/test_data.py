"""Cache, retry and CoinGecko plan/auth handling: the parts that break silently."""
from __future__ import annotations

import io
import json
import os
import urllib.error
from unittest import mock

from depthcheck import data
from support import OfflineCase

FAKE = {"ok": True}


def http_error(code: int, body: bytes = b"") -> urllib.error.HTTPError:
    return urllib.error.HTTPError("http://x", code, "reason", {}, io.BytesIO(body))


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class PlanTest(OfflineCase):
    def test_public_without_key(self):
        self.assertEqual(data.active_plan(), "public")
        base, headers = data.target_for("public")
        self.assertEqual(base, data.CONFIG.public_base)
        self.assertEqual(headers, {})

    def test_auto_starts_on_pro(self):
        self.with_config(api_key="CG-key")
        self.assertEqual(data.active_plan(), "pro")

    def test_pinned_demo(self):
        self.with_config(api_key="CG-key", plan="demo")
        self.assertEqual(data.active_plan(), "demo")
        base, headers = data.target_for("demo")
        self.assertEqual(base, data.CONFIG.public_base)
        self.assertEqual(headers, {"x-cg-demo-api-key": "CG-key"})

    def test_pro_header_is_the_documented_one(self):
        self.with_config(api_key="CG-key", plan="pro")
        base, headers = data.target_for("pro")
        self.assertEqual(base, data.CONFIG.pro_base)
        self.assertEqual(headers, {"x-cg-pro-api-key": "CG-key"})

    def test_set_plan_overrides_detection(self):
        self.with_config(api_key="CG-key")
        data.set_plan("demo")
        self.assertEqual(data.active_plan(), "demo")
        data.set_plan(None)
        self.assertEqual(data.active_plan(), "pro")


class CgRequestTest(OfflineCase):
    def calls(self, payload=None):
        seen = []

        def fake(url, headers=None, body=None, **kwargs):
            seen.append({"url": url, "headers": headers or {}})
            return payload if payload is not None else FAKE

        self.patch_request(fake)
        return seen

    def test_keyless_call_has_no_key_anywhere(self):
        seen = self.calls()
        payload, url = data.cg("/search", {"query": "BONK"})
        self.assertEqual(payload, FAKE)
        self.assertEqual(url, f"{data.CONFIG.public_base}/search?query=BONK")
        self.assertNotIn("api_key", url)
        self.assertEqual(seen[0]["headers"], {})

    def test_pro_key_travels_in_a_header_not_the_url(self):
        self.with_config(api_key="CG-secret")
        seen = self.calls()
        payload, url = data.cg("/coins/bonk")
        self.assertEqual(seen[0]["url"], f"{data.CONFIG.pro_base}/coins/bonk")
        self.assertEqual(seen[0]["headers"].get("x-cg-pro-api-key"), "CG-secret")
        self.assertNotIn("CG-secret", url)
        self.assertNotIn("CG-secret", json.dumps(payload))

    def test_demo_key_uses_the_demo_header(self):
        self.with_config(api_key="CG-demo", plan="demo")
        seen = self.calls()
        data.cg("/ping")
        self.assertEqual(seen[0]["url"], f"{data.CONFIG.public_base}/ping")
        self.assertEqual(seen[0]["headers"].get("x-cg-demo-api-key"), "CG-demo")
        self.assertNotIn("x-cg-pro-api-key", seen[0]["headers"])

    def test_auto_falls_back_to_demo_on_401(self):
        self.with_config(api_key="CG-demo")
        seen = []

        def fake(url, headers=None, body=None, **kwargs):
            seen.append(url)
            if len(seen) == 1:
                raise data.FetchError(url, 401, "API Key Missing")
            return FAKE

        self.patch_request(fake)
        payload, url = data.cg("/ping")
        self.assertEqual(payload, FAKE)
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[0], f"{data.CONFIG.pro_base}/ping")
        self.assertEqual(seen[1], f"{data.CONFIG.public_base}/ping")
        self.assertEqual(data.active_plan(), "demo")

    def test_auto_falls_back_on_the_10010_pro_key_to_demo_host_error(self):
        self.with_config(api_key="CG-pro")
        seen = []

        def fake(url, headers=None, body=None, **kwargs):
            seen.append(url)
            if len(seen) == 1:
                raise data.FetchError(url, 400, '{"error_code":10010,"error_message":"If you are using Pro API key..."}')
            return FAKE

        self.patch_request(fake)
        data.cg("/ping")
        self.assertEqual(len(seen), 2)
        self.assertEqual(data.active_plan(), "demo")

    def test_auto_does_not_fall_back_on_an_unrelated_400(self):
        self.with_config(api_key="CG-pro")

        def fake(url, headers=None, body=None, **kwargs):
            raise data.FetchError(url, 400, "bad parameter")

        self.patch_request(fake)
        with self.assertRaises(data.FetchError) as caught:
            data.cg("/coins/???")
        self.assertEqual(caught.exception.status, 400)
        self.assertEqual(data.active_plan(), "pro")

    def test_pinned_pro_does_not_fall_back(self):
        self.with_config(api_key="CG-demo", plan="pro")
        self.patch_request(lambda url, **kw: (_ for _ in ()).throw(data.FetchError(url, 401, "nope")))
        with self.assertRaises(data.FetchError):
            data.cg("/ping")

    def test_fallback_is_remembered_for_later_calls(self):
        self.with_config(api_key="CG-demo")
        seen = []

        def fake(url, headers=None, body=None, **kwargs):
            seen.append(url)
            if len(seen) == 1:
                raise data.FetchError(url, 401, "API Key Missing")
            return FAKE

        self.patch_request(fake)
        data.cg("/ping")
        data.cg("/ping2")
        self.assertEqual(seen[2], f"{data.CONFIG.public_base}/ping2")


class CacheTest(OfflineCase):
    def test_second_call_is_served_from_cache(self):
        hits = []

        def fake(url, **kwargs):
            hits.append(url)
            return {"n": len(hits)}

        self.patch_request(fake)
        first, _ = data.cg("/coins/bonk", ttl=60)
        second, _ = data.cg("/coins/bonk", ttl=60)
        self.assertEqual(first, second)
        self.assertEqual(len(hits), 1)

    def test_expired_entry_is_refetched(self):
        hits = []

        def fake(url, **kwargs):
            hits.append(url)
            return {"n": len(hits)}

        self.patch_request(fake)
        data.cg("/coins/bonk", ttl=-1)
        data.cg("/coins/bonk", ttl=-1)
        self.assertEqual(len(hits), 2)

    def test_different_keys_do_not_share_a_cache_entry(self):
        hits = []

        def fake(url, **kwargs):
            hits.append(url)
            return {"n": len(hits)}

        self.patch_request(fake)
        self.with_config(api_key="CG-one")
        data.cg("/coins/bonk")
        self.with_config(api_key="CG-two")
        data.cg("/coins/bonk")
        self.assertEqual(len(hits), 2)

    def test_corrupt_cache_file_is_ignored(self):
        self.patch_request(lambda url, **kw: {"ok": 1})
        data._cache_put("corrupt-me", {"ok": 1})
        path = data._cache_path("corrupt-me")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        self.assertIs(data._cache_get("corrupt-me", 60), data._MISS)

    def test_cache_roundtrip_keeps_none(self):
        data._cache_put("nulls", None)
        self.assertIsNone(data._cache_get("nulls", 60))

    def test_cache_dir_is_created(self):
        data._cache_put("x", 1)
        self.assertTrue(os.path.isfile(data._cache_path("x")))


class RequestRetryTest(OfflineCase):
    def test_429_then_success(self):
        calls = []

        def fake_urlopen(req, timeout=None):
            calls.append(req.full_url)
            if len(calls) == 1:
                raise http_error(429)
            return FakeResponse({"value": 1})

        with mock.patch.object(data.urllib.request, "urlopen", fake_urlopen), \
                mock.patch("time.sleep", lambda s: None):
            self.assertEqual(data._request("http://x/a"), {"value": 1})
        self.assertEqual(len(calls), 2)

    def test_401_is_not_retried(self):
        calls = []

        def fake_urlopen(req, timeout=None):
            calls.append(req.full_url)
            raise http_error(401, b'{"error":"bad key"}')

        with mock.patch.object(data.urllib.request, "urlopen", fake_urlopen), \
                mock.patch("time.sleep", lambda s: None):
            with self.assertRaises(data.FetchError) as caught:
                data._request("http://x/a")
        self.assertEqual(caught.exception.status, 401)
        self.assertIn("bad key", caught.exception.detail)
        self.assertEqual(len(calls), 1)

    def test_retry_exhaustion_reports_it(self):
        def fake_urlopen(req, timeout=None):
            raise http_error(503)

        with mock.patch.object(data.urllib.request, "urlopen", fake_urlopen), \
                mock.patch("time.sleep", lambda s: None):
            with self.assertRaises(data.FetchError) as caught:
                data._request("http://x/a", tries=2)
        self.assertEqual(caught.exception.status, 503)

    def test_network_error_retries_then_succeeds(self):
        calls = []

        def fake_urlopen(req, timeout=None):
            calls.append(1)
            if len(calls) < 3:
                raise urllib.error.URLError("no route")
            return FakeResponse({"ok": True})

        with mock.patch.object(data.urllib.request, "urlopen", fake_urlopen), \
                mock.patch("time.sleep", lambda s: None):
            self.assertEqual(data._request("http://x/a", tries=3), {"ok": True})
        self.assertEqual(len(calls), 3)

    def test_throttle_waits_between_calls(self):
        self.with_config(min_interval=5.0)
        slept = []
        data._last_call["t"] = __import__("time").time()
        with mock.patch("time.sleep", lambda s: slept.append(s)):
            data._throttle()
        self.assertTrue(slept and slept[0] > 4.0)


class SolanaRequestTest(OfflineCase):
    def test_rpc_error_is_raised(self):
        self.patch_request(lambda url, data=None, headers=None, **kw: {"jsonrpc": "2.0", "error": {"code": -32602}})
        with self.assertRaises(data.FetchError) as caught:
            data.solana("getAccountInfo", ["x", {}])
        self.assertEqual(caught.exception.status, "rpc-error")

    def test_rpc_result_is_returned_and_cached(self):
        hits = []

        def fake(url, data=None, headers=None, **kw):
            hits.append(1)
            return {"jsonrpc": "2.0", "result": {"value": None}}

        self.patch_request(fake)
        first, _ = data.solana("getTokenLargestAccounts", ["mint-1"])
        second, _ = data.solana("getTokenLargestAccounts", ["mint-1"])
        self.assertEqual(first, {"value": None})
        self.assertEqual(second, {"value": None})
        self.assertEqual(len(hits), 1)

    def test_jsonrpc_body_is_well_formed(self):
        seen = {}

        def fake(url, data=None, headers=None, **kw):
            seen["body"] = json.loads(data)
            seen["headers"] = headers
            return {"result": 1}

        self.patch_request(fake)
        data.solana("getAccountInfo", ["mint", {"encoding": "jsonParsed"}])
        self.assertEqual(seen["body"]["method"], "getAccountInfo")
        self.assertEqual(seen["body"]["params"][0], "mint")
        self.assertEqual(seen["headers"]["Content-Type"], "application/json")


if __name__ == "__main__":
    import unittest
    unittest.main()
