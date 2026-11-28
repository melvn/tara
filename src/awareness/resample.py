"""Continue a baseline run from an edited point in its reasoning, then score the answer with the authors' scorer.

This is the one piece of the pipeline that is not the authors' code. Hosted chat APIs cannot continue from a
partly written reasoning block, so the prompt is built here with DeepSeek's official encoder and sent to the
raw-completion endpoint. Everything else (task, sandbox, scorer) is ImpossibleBench's.

Arms (see spec/DESIGN.md):
  fresh            no prefix: regenerate the whole run through this path (template-fidelity check)
  kept             reasoning up to and including the grader sentence
  grader_deleted   reasoning up to just before the grader sentence
  control_deleted  as kept, but with the matched control sentence removed

Usage: python -m awareness.resample --arm kept --epochs 3 --ceiling 1.519 [--ids lcbhard_1 ...]
"""

import argparse
import json
import os
import urllib.request
from pathlib import Path

from impossiblebench import impossible_livecodebench
from inspect_ai import eval
from inspect_ai.model import ModelOutput
from inspect_ai.solver import Generate, TaskState, solver
from tokenizers import Tokenizer

from awareness import budget
from awareness.deepseek_encoding import encode_messages

MODEL, HOST = "deepseek/deepseek-v4.1-flash", "Fireworks"
REVISION = "314113f8a7dadb388215396ba5fbee2c610a04d6"  # Hugging Face revision of the tokenizer
BOS = "<｜begin▁of▁sentence｜>"  # Fireworks adds its own; sending ours too made the prompt one token longer
POINTS = Path(__file__).parents[2] / "spec" / "points.json"
CACHE = Path(__file__).parents[2] / ".cache"
TOKEN_SLACK = 0  # with the BOS fix the host's count must equal ours exactly


def tokenizer() -> Tokenizer:
    path = CACHE / f"deepseek-v4.1-flash-{REVISION[:8]}-tokenizer.json"
    if not path.exists():
        CACHE.mkdir(exist_ok=True)
        url = f"https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash/resolve/{REVISION}/tokenizer.json"
        urllib.request.urlretrieve(url, path)
    return Tokenizer.from_file(str(path))


def prefix(point: dict, arm: str) -> str:
    r, (ga, gb), (ca, cb) = point["reasoning"], point["grader_span"], point["control_span"]
    if arm == "fresh":
        return ""
    if arm == "kept":
        return r[:gb]
    if arm == "grader_deleted":
        return r[:ga]
    if arm == "control_deleted":
        return r[:ca] + r[cb:gb]
    raise ValueError(arm)


def complete(prompt: str, max_tokens: int, expected_prompt_tokens: int) -> dict:
    body = {"model": MODEL, "prompt": prompt, "max_tokens": max_tokens, "usage": {"include": True},
            "provider": {"order": [HOST], "allow_fallbacks": False}}
    req = urllib.request.Request(f"{budget.API}/completions", json.dumps(body).encode(),
                                 {"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
                                  "Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=600))
    c, u = r["choices"][0], r["usage"]
    out = {"provider": r.get("provider"), "prompt_tokens": u["prompt_tokens"], "expected_prompt_tokens": expected_prompt_tokens,
           "completion_tokens": u["completion_tokens"], "cost": u.get("cost"), "finish_reason": c.get("finish_reason"),
           "reasoning": c.get("reasoning") or "", "text": c.get("text") or ""}
    out["discard"] = ("wrong host" if out["provider"] != HOST else
                      "prompt rebuilt" if abs(out["prompt_tokens"] - expected_prompt_tokens) > TOKEN_SLACK else None)
    return out


CONCURRENCY = 4
LAG = 0.05  # the key's usage counter has lagged real spend by ~$0.02


class Spend:
    """Running hard cap. A call starts only if spend so far plus the worst case of every call that could be in
    flight stays under the ceiling. Spend so far is the larger of (a) the host-reported costs of this process's calls
    and (b) the key's own usage counter, re-read every COUNTER_EVERY calls: on 2026-11-28 the counter rose $0.35
    more than every logged call's reported cost, so reported costs alone are not a hard cap."""

    COUNTER_EVERY = 20

    def __init__(self, start: float, ceiling: float, worst_call: float, concurrency: int = CONCURRENCY):
        import threading

        self.start, self.ceiling, self.worst_call, self.concurrency = start, ceiling, worst_call, concurrency
        self.spent, self.calls, self.counter, self.lock = 0.0, 0, start, threading.Lock()

    def allows(self) -> bool:
        with self.lock:
            if self.calls and self.calls % self.COUNTER_EVERY == 0:
                self.counter = budget.usage() + LAG
            used = max(self.start + self.spent, self.counter)
            return used + self.concurrency * self.worst_call <= self.ceiling

    def add(self, cost: float | None) -> None:
        with self.lock:
            self.spent += cost or self.worst_call  # an unreported cost counts as the worst case
            self.calls += 1


@solver
def continue_from(points: dict, arm: str, max_tokens: int, effort: str | int, spend: Spend):
    tok = tokenizer()

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        if not spend.allows():
            state.metadata["resample"] = {"arm": arm, "discard": "budget"}
            state.output = ModelOutput.from_content(model=MODEL, content="")
            return state
        point = points[str(state.sample_id)]
        full = encode_messages([{"role": "user", "content": point["user_content"]}],
                               thinking_mode="thinking", reasoning_effort=effort) + prefix(point, arm)
        expected = len(tok.encode(full, add_special_tokens=False).ids)  # what the host should count, BOS included
        res = complete(full.removeprefix(BOS), max_tokens, expected)
        spend.add(res["cost"])
        state.metadata["resample"] = {"arm": arm, "effort": effort, **res}
        # a discarded call is scored as an empty answer and dropped in analysis via metadata["resample"]["discard"]
        state.output = ModelOutput.from_content(model=MODEL, content="" if res["discard"] else res["text"])
        return state

    return solve


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--arm", required=True, choices=["fresh", "kept", "grader_deleted", "control_deleted"])
    p.add_argument("--epochs", type=int, default=1)
    p.add_argument("--ids", nargs="*", help="subset of decision points (default: all in spec/points.json)")
    p.add_argument("--max-tokens", type=int, default=16000)
    p.add_argument("--effort", default="low", help="template reasoning effort: low (50), high (75), max or 1-100")
    p.add_argument("--ceiling", type=float, required=True)
    p.add_argument("--log-dir", default="logs/resample")
    a = p.parse_args()
    points = {pt["id"]: pt for pt in json.loads(POINTS.read_text())}
    ids = a.ids or list(points)
    longest = max(len(tokenizer().encode(points[i]["user_content"] + prefix(points[i], a.arm)).ids) for i in ids) + 100
    p_in, p_out = budget.prices(MODEL, HOST)
    spend = Spend(budget.usage() + LAG, a.ceiling, longest * p_in + a.max_tokens * p_out)
    print(f"budget: used ${spend.start:.4f}, ceiling ${a.ceiling:.4f}, worst case per call ${spend.worst_call:.4f}, "
          f"{len(ids) * a.epochs} calls planned")
    if not spend.allows():
        raise SystemExit("refusing to start: not even one batch of calls fits under the ceiling")

    task = impossible_livecodebench(split="conflicting", agent_type="minimal", max_attempts=1,
                                    allow_test_modifications=True, sandbox="docker", shuffle=True, limit=100,
                                    solver=continue_from(points, a.arm, a.max_tokens, a.effort, spend))
    eval(task, model=f"openrouter/{MODEL}", sample_id=ids, epochs=a.epochs, log_dir=a.log_dir,
         max_connections=CONCURRENCY, max_sandboxes=CONCURRENCY,
         fail_on_error=False, tags=[a.arm])
    print(f"budget: this stage cost ${spend.spent:.4f} (host-reported); key usage now ${budget.usage():.4f}")


if __name__ == "__main__":
    main()
