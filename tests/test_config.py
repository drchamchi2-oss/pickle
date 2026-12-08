"""`.env` parsing and configuration resolution."""
from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock

from depthcheck.config import (Config, DEFAULT_RPC, GECKOTERMINAL_BASE, PRO_BASE,
                               PUBLIC_BASE, load_dotenv, parse_env_file)


class ParseEnvFileTest(unittest.TestCase):
    def test_plain_pairs(self):
        self.assertEqual(parse_env_file("A=1\nB=two\n"), {"A": "1", "B": "two"})

    def test_comments_blanks_and_export(self):
        text = "# a comment\n\n  export KEY=value  \nOTHER=v\n"
        self.assertEqual(parse_env_file(text), {"KEY": "value", "OTHER": "v"})

    def test_quotes_keep_spaces_and_hashes(self):
        text = 'URL="https://x/y #notacomment"\nTOKEN=\'a b\'\n'
        self.assertEqual(parse_env_file(text), {"URL": "https://x/y #notacomment", "TOKEN": "a b"})

    def test_inline_comment_on_unquoted_value(self):
        self.assertEqual(parse_env_file("N=2.2 # seconds\n"), {"N": "2.2"})

    def test_value_may_contain_equals(self):
        self.assertEqual(parse_env_file("KEY=abc=def\n"), {"KEY": "abc=def"})

    def test_lines_without_equals_are_skipped(self):
        self.assertEqual(parse_env_file("junk\nA=1\n"), {"A": "1"})

    def test_empty_value_is_kept_as_empty(self):
        self.assertEqual(parse_env_file("KEY=\n"), {"KEY": ""})

    def test_crlf_and_spaces_around_equals(self):
        self.assertEqual(parse_env_file("A = 1 \r\nB=2\r\n"), {"A": "1", "B": "2"})

    def test_dollar_sign_survives(self):
        self.assertEqual(parse_env_file("KEY=pa$$word\n"), {"KEY": "pa$$word"})


class LoadDotenvTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="depthcheck-env-")
        self.path = os.path.join(self.dir, ".env")

    def write(self, text):
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def test_values_are_applied(self):
        self.write("COINGECKO_API_KEY=CG-abc\nCOINGECKO_PLAN=pro\n")
        env = {}
        load_dotenv(self.path, env)
        self.assertEqual(env["COINGECKO_API_KEY"], "CG-abc")
        self.assertEqual(env["COINGECKO_PLAN"], "pro")

    def test_real_environment_wins(self):
        self.write("COINGECKO_API_KEY=from-file\n")
        env = {"COINGECKO_API_KEY": "from-shell"}
        load_dotenv(self.path, env)
        self.assertEqual(env["COINGECKO_API_KEY"], "from-shell")

    def test_empty_shell_variable_does_not_shadow_the_file(self):
        self.write("COINGECKO_API_KEY=from-file\n")
        env = {"COINGECKO_API_KEY": ""}
        load_dotenv(self.path, env)
        self.assertEqual(env["COINGECKO_API_KEY"], "from-file")

    def test_missing_file_is_not_an_error(self):
        self.assertEqual(load_dotenv(os.path.join(self.dir, "nope"), {}), {})

    def test_none_disables_loading(self):
        self.write("A=1\n")
        env = {}
        self.assertEqual(load_dotenv("none", env), {})
        self.assertEqual(env, {})


class ConfigTest(unittest.TestCase):
    def test_defaults_without_key(self):
        cfg = Config.from_env(environ={})
        self.assertEqual(cfg.api_key, "")
        self.assertEqual(cfg.plan, "auto")
        self.assertEqual(cfg.public_base, PUBLIC_BASE)
        self.assertEqual(cfg.pro_base, PRO_BASE)
        self.assertEqual(cfg.rpc_url, DEFAULT_RPC)
        self.assertEqual(cfg.effective_min_interval, 2.2)
        self.assertTrue(os.path.isabs(cfg.cache_dir))
        self.assertEqual(cfg.onchain_base_for("public"), GECKOTERMINAL_BASE)

    def test_key_makes_calls_faster(self):
        cfg = Config.from_env(environ={"COINGECKO_API_KEY": "CG-x"})
        self.assertEqual(cfg.effective_min_interval, 0.15)

    def test_min_interval_override(self):
        cfg = Config.from_env(environ={"DEPTHCHECK_MIN_INTERVAL": "0.5"})
        self.assertEqual(cfg.effective_min_interval, 0.5)

    def test_min_interval_never_negative(self):
        cfg = Config.from_env(environ={"DEPTHCHECK_MIN_INTERVAL": "-1"})
        self.assertEqual(cfg.effective_min_interval, 0.0)

    def test_plan_is_case_folded_and_validated(self):
        self.assertEqual(Config.from_env(environ={"COINGECKO_PLAN": "PRO"}).plan, "pro")
        self.assertEqual(Config.from_env(environ={"COINGECKO_PLAN": "nonsense"}).plan, "auto")

    def test_onchain_base_for_pro_needs_a_key(self):
        self.assertEqual(Config.from_env(environ={"COINGECKO_API_KEY": "CG-x"}).onchain_base_for("pro"),
                         f"{PRO_BASE}/onchain")
        self.assertEqual(Config.from_env(environ={}).onchain_base_for("pro"), GECKOTERMINAL_BASE)

    def test_explicit_onchain_base_wins(self):
        cfg = Config.from_env(environ={"COINGECKO_API_KEY": "CG-x", "COINGECKO_ONCHAIN_BASE": "http://mock/onchain"})
        self.assertEqual(cfg.onchain_base_for("pro"), "http://mock/onchain")

    def test_bases_can_be_overridden_and_strip_slashes(self):
        cfg = Config.from_env(environ={"COINGECKO_PRO_BASE": "https://proxy.example/api/"})
        self.assertEqual(cfg.pro_base, "https://proxy.example/api")

    def test_relative_cache_dir_is_rooted_at_the_project(self):
        cfg = Config.from_env(environ={"DEPTHCHECK_CACHE": "tmp-cache"})
        self.assertTrue(cfg.cache_dir.endswith(os.path.join("tmp-cache")))
        self.assertTrue(os.path.isabs(cfg.cache_dir))

    def test_masked_key_never_shows_the_middle(self):
        cfg = Config.from_env(environ={"COINGECKO_API_KEY": "CG-ExampleKeyOnlyForTests012345"})
        masked = cfg.masked_key()
        self.assertTrue(masked.startswith("CG-Exa"))
        self.assertTrue(masked.endswith("2345"))
        self.assertNotIn("KeyOnlyFor", masked)

    def test_masked_key_handles_short_and_missing(self):
        self.assertEqual(Config.from_env(environ={}).masked_key(), "(none)")
        self.assertEqual(Config.from_env(environ={"COINGECKO_API_KEY": "abc"}).masked_key(), "ab…")

    def test_env_file_is_reported_when_loaded(self):
        d = tempfile.mkdtemp(prefix="depthcheck-env-")
        path = os.path.join(d, ".env")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("COINGECKO_API_KEY=CG-file\n")
        with mock.patch.dict(os.environ, {}, clear=True):
            cfg = Config.from_env(env_file=path)
        self.assertEqual(cfg.env_file, path)
        self.assertEqual(cfg.api_key, "CG-file")

    def test_env_file_not_reported_when_absent(self):
        cfg = Config.from_env(environ={})
        self.assertEqual(cfg.env_file, "")


if __name__ == "__main__":
    unittest.main()
