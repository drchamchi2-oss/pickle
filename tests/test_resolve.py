"""Ticker / coin-id / mint resolution: the step that decides what we are even scoring."""
from __future__ import annotations

from depthcheck import data
from support import OfflineCase, fixture

MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"


def market(coin_id, symbol, name, solana=None):
    return {"id": coin_id, "symbol": symbol, "name": name,
            "platforms": {"solana": solana} if solana else {"ethereum": "0xabc"}}


class MintQueryTest(OfflineCase):
    def test_mint_address_is_confirmed_on_chain(self):
        self.patch("mint_info", lambda mint: ({"decimals": 5, "supply_raw": 1, "mint_authority": None,
                                               "freeze_authority": None}, "rpc"))
        self.patch("_search", lambda q: self.fail("a mint must not be searched as a ticker"))
        token = data.resolve_token(MINT, require_solana=True)
        self.assertEqual(token, {"id": None, "symbol": "", "name": "", "mint": MINT, "via": "mint"})

    def test_lookalike_that_is_not_a_mint_falls_through_to_search(self):
        def no_mint(mint):
            raise data.FetchError("rpc", "not-a-mint", mint)

        self.patch("mint_info", no_mint)
        self.patch("_search", lambda q: [{"id": "somecoin", "symbol": "SOME", "name": "Some"}])
        self.patch("coin_market", lambda cid: (market(cid, "SOME", "Some"), "url"))
        token = data.resolve_token("9" * 44)
        self.assertEqual(token["via"], "search")
        self.assertEqual(token["id"], "somecoin")

    def test_mint_we_could_not_reach_says_so(self):
        self.patch("mint_info", lambda mint: (_ for _ in ()).throw(data.FetchError("rpc", 429, "rate limited")))
        with self.assertRaises(data.ResolutionError) as caught:
            data.resolve_token(MINT)
        self.assertIn("Solana", str(caught.exception))
        self.assertIn("429", str(caught.exception))


class SearchQueryTest(OfflineCase):
    def test_first_hit_wins_without_the_solana_requirement(self):
        self.patch("_search", lambda q: [{"id": "bonk", "symbol": "bonk", "name": "Bonk"},
                                         {"id": "dogebonk", "symbol": "DOBO", "name": "DogeBonk"}])
        self.patch("coin_market", lambda cid: (market(cid, "BONK", "Bonk"), "url"))
        token = data.resolve_token("BONK")
        self.assertEqual(token["symbol"], "BONK")
        self.assertEqual(token["mint"], None)

    def test_require_solana_skips_a_non_solana_hit(self):
        seen = []

        def fake_market(coin_id):
            seen.append(coin_id)
            if coin_id == "soil":
                return market("soil", "SOIL", "Soil"), "url-soil"
            return market(coin_id, "CAT", "Catcoin", solana="CATMINT"), "url-cat"

        self.patch("_search", lambda q: [{"id": "soil", "symbol": "SOIL", "name": "Soil"},
                                         {"id": "catcoin-6", "symbol": "CAT", "name": "Catcoin"}])
        self.patch("coin_market", fake_market)
        token = data.resolve_token("CAT", require_solana=True)
        self.assertEqual(seen, ["soil", "catcoin-6"])
        self.assertEqual(token["id"], "catcoin-6")
        self.assertEqual(token["mint"], "CATMINT")
        self.assertEqual(token["_market_url"], "url-cat")

    def test_coin_id_missing_from_search_is_still_resolved(self):
        self.patch("_search", lambda q: [])
        self.patch("coin_market", lambda cid: (market("catcoin-6", "CAT", "Catcoin", solana="CATMINT"), "u"))
        token = data.resolve_token("catcoin-6", require_solana=True)
        self.assertEqual(token["id"], "catcoin-6")
        self.assertEqual(token["via"], "id")
        self.assertEqual(token["mint"], "CATMINT")

    def test_non_solana_token_is_refused_with_the_reason(self):
        self.patch("_search", lambda q: [])
        self.patch("coin_market", lambda cid: (market("soil", "SOIL", "Soil"), "u"))
        with self.assertRaises(data.ResolutionError) as caught:
            data.resolve_token("soil", require_solana=True)
        self.assertIn("Soil", str(caught.exception))
        self.assertIn("Solana", str(caught.exception))

    def test_non_solana_first_hit_is_refused_when_no_other_hit_qualifies(self):
        self.patch("_search", lambda q: [{"id": "soil", "symbol": "SOIL", "name": "Soil"}])
        self.patch("coin_market", lambda cid: (market("soil", "SOIL", "Soil"), "u"))
        with self.assertRaises(data.ResolutionError):
            data.resolve_token("soil", require_solana=True)

    def test_unknown_query(self):
        self.patch("_search", lambda q: [])
        self.patch("coin_market", lambda cid: (_ for _ in ()).throw(data.FetchError("u", 404)))
        with self.assertRaises(data.ResolutionError) as caught:
            data.resolve_token("qqqqzzzz")
        self.assertIn("qqqqzzzz", str(caught.exception))

    def test_empty_query(self):
        with self.assertRaises(data.ResolutionError):
            data.resolve_token("   ")

    def test_market_payload_is_reused_not_refetched(self):
        payload = fixture("cg_coin_bonk")
        self.patch("_search", lambda q: [{"id": "bonk", "symbol": "BONK", "name": "Bonk"}])
        self.patch("coin_market", lambda cid: (payload, "url-bonk"))
        token = data.resolve_token("BONK", require_solana=True)
        self.assertIs(token["_market"], payload)
        self.assertEqual(token["mint"], "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")


if __name__ == "__main__":
    import unittest
    unittest.main()
