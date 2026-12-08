"""Shared helpers: real recorded API payloads and an offline data configuration."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

from depthcheck import data
from depthcheck.config import Config

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def fixture(name: str):
    with open(os.path.join(FIXTURES, f"{name}.json"), "r", encoding="utf-8") as fh:
        return json.load(fh)


class OfflineCase(unittest.TestCase):
    """A data module pointed at a throwaway cache with no network allowed."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="depthcheck-test-")
        self._orig = data.CONFIG
        data.configure(Config(cache_dir=self.tmp, min_interval=0.0, api_key="", plan="auto"))

    def tearDown(self):
        data.configure(self._orig)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def with_config(self, **kwargs):
        options = {"cache_dir": self.tmp, "min_interval": 0.0}
        options.update(kwargs)
        data.configure(Config(**options))

    def patch_request(self, fake):
        patcher = mock.patch.object(data, "_request", fake)
        patcher.start()
        self.addCleanup(patcher.stop)
        return fake

    def patch(self, name, value):
        patcher = mock.patch.object(data, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)
        return value


def bonk_bundle(include_chart: bool = True) -> dict:
    """The seven payloads a full BONK check consumes, straight from the recorded fixtures."""
    mint = fixture("rpc_mint_bonk")
    bundle = {
        "search": fixture("cg_search_bonk"),
        "market": fixture("cg_coin_bonk"),
        "chart": fixture("cg_chart_bonk") if include_chart else None,
        "info": fixture("cgonchain_info_bonk"),
        "pools": fixture("cgonchain_pools_bonk"),
        "mint": mint,
        "largest": {"jsonrpc": "2.0", "result": {"value": [
            {"address": "1nc1nerator11111111111111111111111111111111", "amount": "1000000000000000",
             "uiAmountString": "10000000000"},
            {"address": "HolderA", "amount": "4000000000000000", "uiAmountString": "40000000000"},
            {"address": "HolderB", "amount": "1000000000000000", "uiAmountString": "10000000000"},
        ]}},
    }
    return bundle
