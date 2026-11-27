"""Spend guard: refuse to start a stage whose worst-case cost would push the key past its ceiling.

The ceiling is an absolute OpenRouter key usage in dollars (usage at the start of the budget + the budget).
"""

import json
import os
import urllib.request

API = "https://openrouter.ai/api/v1"


def _get(path: str) -> dict:
    req = urllib.request.Request(API + path, headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"})
    return json.load(urllib.request.urlopen(req, timeout=30))


def usage() -> float:
    """Dollars used so far on the key in OPENROUTER_API_KEY."""
    return float(_get("/key")["data"]["usage"])


def prices(model: str, host: str) -> tuple[float, float]:
    """(input, output) dollars per token for `model` on `host`; the dearest endpoint if the host has several."""
    eps = [e for e in _get(f"/models/{model}/endpoints")["data"]["endpoints"] if e["provider_name"] == host]
    if not eps:
        raise RuntimeError(f"{host} does not serve {model}")
    return max(float(e["pricing"]["prompt"]) for e in eps), max(float(e["pricing"]["completion"]) for e in eps)


def guard(model: str, host: str, calls: int, input_tokens: int, max_output_tokens: int, ceiling: float) -> float:
    """Raise unless the worst case of this stage fits under the ceiling. Returns usage before the stage."""
    p_in, p_out = prices(model, host)
    worst = calls * (input_tokens * p_in + max_output_tokens * p_out)
    used = usage()
    print(f"budget: used ${used:.4f}, ceiling ${ceiling:.4f}, this stage worst case ${worst:.4f} "
          f"({calls} calls x {max_output_tokens} out tokens on {host})")
    if used + worst > ceiling:
        raise SystemExit(f"refusing to start: worst case would reach ${used + worst:.4f} > ceiling ${ceiling:.4f}")
    return used
