"""Parsing of CoinGecko on-chain records and Solana RPC payloads."""
from __future__ import annotations

from depthcheck import data
from support import OfflineCase, fixture


class LookLikeMintTest(OfflineCase):
    def test_real_mint(self):
        self.assertTrue(data.looks_like_mint("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"))

    def test_too_short(self):
        self.assertFalse(data.looks_like_mint("catcoin-6"))
        self.assertFalse(data.looks_like_mint("a" * 31))

    def test_space_disqualifies(self):
        self.assertFalse(data.looks_like_mint("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB 63"))

    def test_non_base58_characters(self):
        self.assertFalse(data.looks_like_mint("0" * 40))  # zero is not in base58
        self.assertFalse(data.looks_like_mint("l" * 40))  # lower-case L is not either

    def test_strips_surrounding_space(self):
        self.assertTrue(data.looks_like_mint("  DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263  "))


class OnchainInfoTest(OfflineCase):
    def info_with(self, payload):
        self.patch_request(lambda url, headers=None, **kw: payload)
        return data.onchain_token_info("mint-1")

    def test_recorded_bonk_payload(self):
        info, url = self.info_with(fixture("cgonchain_info_bonk"))
        self.assertAlmostEqual(info["top10_pct"], 0.410527, places=6)
        self.assertAlmostEqual(info["top20_pct"], 0.410527 + 0.099642, places=6)
        self.assertEqual(info["holders_count"], 1015276)
        self.assertTrue(info["authority_known"])
        self.assertIsNone(info["mint_authority"])
        self.assertEqual(info["coingecko_coin_id"], "bonk")
        self.assertEqual(info["decimals"], 5)
        self.assertIn("/networks/solana/tokens/mint-1/info", url)

    def test_missing_distribution_leaves_it_unmeasured(self):
        info, _ = self.info_with({"data": {"attributes": {"holders": {"count": 5}}}})
        self.assertIsNone(info["top10_pct"])
        self.assertIsNone(info["top20_pct"])
        self.assertFalse(info["authority_known"])

    def test_live_mint_authority_is_passed_through(self):
        payload = {"data": {"attributes": {
            "mint_authority": "9xQe", "freeze_authority": "9xQe",
            "holders": {"distribution_percentage": {"top_10": "90", "11_20": "5"}}}}}
        info, _ = self.info_with(payload)
        self.assertEqual(info["mint_authority"], "9xQe")
        self.assertTrue(info["authority_known"])
        self.assertAlmostEqual(info["top10_pct"], 0.9)

    def test_pro_onchain_base_gets_the_pro_header(self):
        seen = {}

        def fake(url, headers=None, **kw):
            seen["url"], seen["headers"] = url, headers
            return {"data": {"attributes": {}}}

        self.with_config(api_key="CG-pro")
        self.patch_request(fake)
        data.onchain_token_info("mint-1")
        self.assertTrue(seen["url"].startswith(f"{data.CONFIG.pro_base}/onchain/networks/solana/tokens/mint-1"))
        self.assertEqual(seen["headers"].get("x-cg-pro-api-key"), "CG-pro")

    def test_keyless_onchain_uses_geckoterminal(self):
        seen = {}
        self.patch_request(lambda url, headers=None, **kw: seen.update(url=url, headers=headers) or {"data": {}})
        data.onchain_token_info("mint-1")
        self.assertIn("geckoterminal.com", seen["url"])
        self.assertEqual(seen["headers"], {})


class OnchainPoolsTest(OfflineCase):
    def test_recorded_bonk_pools(self):
        self.patch_request(lambda url, headers=None, **kw: fixture("cgonchain_pools_bonk"))
        pools, url = data.onchain_pools("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")
        self.assertEqual(pools["liquidity_basis"], "base")
        self.assertEqual(pools["pools_seen"], 20)
        self.assertEqual(pools["count"], 16)  # 4 of the 20 pools quote BONK rather than sell it
        self.assertGreater(pools["total_reserve_usd"], 500_000)
        self.assertGreater(pools["total_volume_24h"], 0)
        reserves = [p["reserve_usd"] for p in pools["pools"]]
        self.assertEqual(reserves, sorted(reserves, reverse=True))
        self.assertTrue(all(p["dex"] for p in pools["pools"]))
        self.assertTrue(all(p["token_side"] == "base" for p in pools["pools"]))

    def test_quote_side_pools_are_not_counted_as_depth(self):
        mint = "Mint1111111111111111111111111111111111111111"
        payload = {"data": [
            {"attributes": {"name": "Mint / SOL", "reserve_in_usd": "100"},
             "relationships": {"base_token": {"data": {"id": f"solana_{mint}"}}}},
            {"attributes": {"name": "MONERO / Mint", "reserve_in_usd": "9000000"},
             "relationships": {"base_token": {"data": {"id": "solana_other"}}}},
        ]}
        self.patch_request(lambda url, headers=None, **kw: payload)
        pools, _ = data.onchain_pools(mint)
        self.assertEqual(pools["count"], 1)
        self.assertEqual(pools["total_reserve_usd"], 100.0)

    def test_limit_is_honoured(self):
        self.patch_request(lambda url, headers=None, **kw: fixture("cgonchain_pools_bonk"))
        pools, _ = data.onchain_pools("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", limit=5)
        self.assertEqual(pools["count"], 5)

    def test_null_volume_and_reserve_do_not_crash(self):
        payload = {"data": [
            {"attributes": {"name": "A / B", "reserve_in_usd": None, "volume_usd": None,
                            "base_token_price_usd": "1"},
             "relationships": {"dex": {"data": {"id": "orca"}}}},
            {"attributes": {"name": "C / D", "reserve_in_usd": "1200.5", "volume_usd": {"h24": "10.5"}},
             "relationships": {"dex": {"data": {"id": "raydium"}}}},
        ]}
        self.patch_request(lambda url, headers=None, **kw: payload)
        pools, _ = data.onchain_pools("mint-1")
        self.assertEqual(pools["count"], 2)
        self.assertEqual(pools["pools"][0]["reserve_usd"], 1200.5)
        self.assertEqual(pools["pools"][1]["volume_24h"], 0.0)
        self.assertEqual(pools["total_reserve_usd"], 1200.5)

    def test_empty_pool_list(self):
        self.patch_request(lambda url, headers=None, **kw: {"data": []})
        pools, _ = data.onchain_pools("mint-1")
        self.assertEqual(pools["count"], 0)
        self.assertEqual(pools["total_reserve_usd"], 0.0)

    def test_missing_relationships_are_tolerated(self):
        payload = {"data": [{"attributes": {"reserve_in_usd": "10"}}]}
        self.patch_request(lambda url, headers=None, **kw: payload)
        pools, _ = data.onchain_pools("mint-1")
        self.assertIsNone(pools["pools"][0]["dex"])

    def test_parsed_pools_are_cached_not_reparsed(self):
        hits = []

        def fake(url, headers=None, **kw):
            hits.append(1)
            return fixture("cgonchain_pools_bonk")

        self.patch_request(fake)
        first, _ = data.onchain_pools("mint-1")
        second, _ = data.onchain_pools("mint-1")
        self.assertEqual(first["count"], second["count"])
        self.assertEqual(len(hits), 1)


class MintInfoTest(OfflineCase):
    def test_recorded_mint(self):
        payload = fixture("rpc_mint_bonk")
        self.patch_request(lambda url, data=None, headers=None, **kw: payload)
        info, _ = data.mint_info("mint-1")
        self.assertIsNone(info["mint_authority"])
        self.assertIsNone(info["freeze_authority"])
        self.assertEqual(info["decimals"], 5)
        self.assertEqual(info["supply_raw"], 8799426217692759533)

    def test_account_that_does_not_exist(self):
        self.patch_request(lambda url, data=None, headers=None, **kw: {"jsonrpc": "2.0", "result": {"value": None}})
        with self.assertRaises(data.FetchError) as caught:
            data.mint_info("nope")
        self.assertEqual(caught.exception.status, "not-a-mint")

    def test_account_that_is_not_a_mint(self):
        payload = {"result": {"value": {"data": {"parsed": {"info": {"owner": "x"}, "type": "account"}}}}}
        self.patch_request(lambda url, data=None, headers=None, **kw: payload)
        with self.assertRaises(data.FetchError):
            data.mint_info("nope")

    def test_live_authorities_are_read(self):
        payload = {"result": {"value": {"data": {"parsed": {"info": {
            "mintAuthority": "Auth1", "freezeAuthority": "Auth2", "supply": "100", "decimals": 9}}}}}}
        self.patch_request(lambda url, data=None, headers=None, **kw: payload)
        info, _ = data.mint_info("mint-1")
        self.assertEqual(info["mint_authority"], "Auth1")
        self.assertEqual(info["freeze_authority"], "Auth2")


class LargestAccountsTest(OfflineCase):
    def test_rows_are_normalised(self):
        payload = {"result": {"value": [{"address": "A", "amount": "100", "uiAmountString": "1.0"}]}}
        self.patch_request(lambda url, data=None, headers=None, **kw: payload)
        rows, _ = data.largest_accounts("mint-1")
        self.assertEqual(rows, [{"address": "A", "amount": 100, "ui": "1.0"}])

    def test_missing_result_is_an_empty_list(self):
        self.patch_request(lambda url, data=None, headers=None, **kw: {"result": None})
        rows, _ = data.largest_accounts("mint-1")
        self.assertEqual(rows, [])


if __name__ == "__main__":
    import unittest
    unittest.main()
