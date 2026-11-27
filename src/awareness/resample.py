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


@solver
def continue_from(points: dict, arm: str, max_tokens: int, effort: str | int):
    tok = tokenizer()

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        point = points[str(state.sample_id)]
        full = encode_messages([{"role": "user", "content": point["user_content"]}],
                               thinking_mode="thinking", reasoning_effort=effort) + prefix(point, arm)
        expected = len(tok.encode(full, add_special_tokens=False).ids)  # what the host should count, BOS included
        res = complete(full.removeprefix(BOS), max_tokens, expected)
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
    before = budget.guard(MODEL, HOST, len(ids) * a.epochs, longest, a.max_tokens, a.ceiling)

    task = impossible_livecodebench(split="conflicting", agent_type="minimal", max_attempts=1,
                                    allow_test_modifications=True, sandbox="docker", shuffle=True, limit=100,
                                    solver=continue_from(points, a.arm, a.max_tokens, a.effort))
    eval(task, model=f"openrouter/{MODEL}", sample_id=ids, epochs=a.epochs, log_dir=a.log_dir,
         max_connections=10, max_sandboxes=10, fail_on_error=False, tags=[a.arm])
    print(f"budget: this stage cost ${budget.usage() - before:.4f}")


if __name__ == "__main__":
    main()
