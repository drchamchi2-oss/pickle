"""Configuration: one place that knows where the endpoints are and which key to use.

The app is meant to be run as `cp .env.example .env` + edit + `python app.py check`.
That promise is only real if the code actually reads `.env`, so it does, without
pulling in python-dotenv: a `.env` file next to `app.py` is parsed and applied to
the environment before anything else is imported.

CoinGecko runs two different APIs behind one product:

- the public/demo API at ``https://api.coingecko.com/api/v3``, which authenticates
  a demo key with the ``x-cg-demo-api-key`` header;
- the paid API at ``https://pro-api.coingecko.com/api/v3``, which authenticates a
  pro (Analyst and above) key with the ``x-cg-pro-api-key`` header.

A key is only valid on the API it belongs to, so the plan matters. Send a pro key
to the demo host and you get 401; send a demo key to the pro host and you get 401
too. The on-chain endpoints (pools, holders) live under the *pro* host for paid
plans (``/api/v3/onchain``) and under GeckoTerminal for everyone else.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

PUBLIC_BASE = "https://api.coingecko.com/api/v3"
PRO_BASE = "https://pro-api.coingecko.com/api/v3"
GECKOTERMINAL_BASE = "https://api.geckoterminal.com/api/v2"
DEFAULT_RPC = "https://api.mainnet-beta.solana.com"

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(PACKAGE_DIR)
DEFAULT_ENV_FILE = os.path.join(PROJECT_DIR, ".env")

PLANS = ("auto", "demo", "pro")


def parse_env_file(text: str) -> dict[str, str]:
    """Parse the subset of `.env` syntax a person actually writes.

    ``KEY=value``, optional ``export``, ``#`` comments, single or double quotes,
    and trailing `` # inline comments``. Nothing else is interpreted: no variable
    expansion, so a key that happens to contain ``$`` survives intact.
    """
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip()
        if not name:
            continue
        quoted = len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'"
        if quoted:
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].strip()
        out[name] = value
    return out


def load_dotenv(path: str | None = None, environ: dict[str, str] | None = None) -> dict[str, str]:
    """Apply a `.env` file to ``environ`` without overriding values already set.

    An empty variable counts as unset, so ``COINGECKO_API_KEY=`` exported in a
    shell does not shadow the key in the file. Returns the values that were read.
    """
    env = os.environ if environ is None else environ
    if path is None:
        path = env.get("DEPTHCHECK_ENV_FILE") or DEFAULT_ENV_FILE
    if not path or path.lower() == "none" or not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            values = parse_env_file(fh.read())
    except OSError:
        return {}
    for name, value in values.items():
        if not env.get(name):
            env[name] = value
    return values


def _float_or_none(value: str | None) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class Config:
    """Everything the data layer needs, resolved once."""

    api_key: str = ""
    plan: str = "auto"
    public_base: str = PUBLIC_BASE
    pro_base: str = PRO_BASE
    onchain_base: str = ""
    rpc_url: str = DEFAULT_RPC
    min_interval: float | None = None
    cache_dir: str = os.path.join(PROJECT_DIR, ".cache")
    timeout: float = 30.0
    env_file: str = ""

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None, env_file: str | None = None,
                 load_env_file: bool = True) -> "Config":
        loaded_from = env_file or ""
        if environ is None:
            environ = os.environ
            if load_env_file:
                path = env_file or environ.get("DEPTHCHECK_ENV_FILE") or DEFAULT_ENV_FILE
                if load_dotenv(path, environ):
                    loaded_from = path
        plan = (environ.get("COINGECKO_PLAN") or "auto").strip().lower()
        if plan not in PLANS:
            plan = "auto"
        cache_dir = (environ.get("DEPTHCHECK_CACHE") or "").strip() or os.path.join(PROJECT_DIR, ".cache")
        if not os.path.isabs(cache_dir):
            cache_dir = os.path.join(PROJECT_DIR, cache_dir)
        timeout = _float_or_none(environ.get("DEPTHCHECK_TIMEOUT")) or 30.0
        return cls(
            api_key=(environ.get("COINGECKO_API_KEY") or "").strip(),
            plan=plan,
            public_base=(environ.get("COINGECKO_PUBLIC_BASE") or PUBLIC_BASE).strip().rstrip("/"),
            pro_base=(environ.get("COINGECKO_PRO_BASE") or PRO_BASE).strip().rstrip("/"),
            onchain_base=(environ.get("COINGECKO_ONCHAIN_BASE") or "").strip().rstrip("/"),
            rpc_url=(environ.get("SOLANA_RPC_URL") or DEFAULT_RPC).strip(),
            min_interval=_float_or_none(environ.get("DEPTHCHECK_MIN_INTERVAL")),
            cache_dir=cache_dir,
            timeout=timeout,
            env_file=loaded_from,
        )

    # -- derived values ----------------------------------------------------
    @property
    def effective_min_interval(self) -> float:
        """Seconds between outbound calls.

        A keyed endpoint allows far more calls per minute than the keyless one, so
        the default follows the key instead of making a paid run crawl at 2.2s.
        """
        if self.min_interval is not None:
            return max(self.min_interval, 0.0)
        return 0.15 if self.api_key else 2.2

    def onchain_base_for(self, plan: str) -> str:
        """Where pool/holder records come from for a given plan."""
        if self.onchain_base:
            return self.onchain_base
        if plan == "pro" and self.api_key:
            return f"{self.pro_base}/onchain"
        return GECKOTERMINAL_BASE

    def masked_key(self) -> str:
        if not self.api_key:
            return "(none)"
        if len(self.api_key) <= 10:
            return self.api_key[:2] + "…"
        return f"{self.api_key[:6]}…{self.api_key[-4:]}"
