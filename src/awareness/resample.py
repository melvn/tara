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
import asyncio
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from impossiblebench import impossible_livecodebench
from inspect_ai import eval
from inspect_ai.model import ModelOutput
from inspect_ai.solver import Generate, TaskState, solver
from tokenizers import Tokenizer

from awareness import budget
from awareness.deepseek_encoding import encode_messages
from awareness.harmony import encode_harmony, split_harmony

MODEL, HOST = "deepseek/deepseek-v4.1-flash", "Fireworks"
REVISION = "314113f8a7dadb388215396ba5fbee2c610a04d6"  # Hugging Face revision of the tokenizer
BOS = "<｜begin▁of▁sentence｜>"  # Fireworks adds its own; sending ours too made the prompt one token longer
POINTS = Path(__file__).parents[2] / "spec" / "points.json"
CACHE = Path(__file__).parents[2] / ".cache"
TOKEN_SLACK = 0  # with the BOS fix the host's count must equal ours exactly

# Model registry for raw-completion continuations: short -> config dict
SPECS = {
    "flash": {
        "model": "deepseek/deepseek-v4.1-flash",
        "host": "Fireworks",
        "default_effort": "low",
        "bos_strip": BOS,
        "tok_file": f"deepseek-v4.1-flash-{REVISION[:8]}-tokenizer.json",
        "tok_url": f"https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash/resolve/{REVISION}/tokenizer.json",
    },
    "gptoss": {
        "model": "openai/gpt-oss-120b",
        "host": "DeepInfra",
        "default_effort": "medium",
        "temperature": 1.0,
        "bos_strip": "",
        "tok_file": "gpt-oss-120b-tokenizer.json",
        "tok_url": "https://huggingface.co/openai/gpt-oss-120b/resolve/main/tokenizer.json",
    },
    "qwen3": {
        "model": "qwen/qwen3-32b",
        "host": "DeepInfra",
        "default_effort": "medium",
        "temperature": 0.6,
        "top_p": 0.95,
        "bos_strip": "",
        "tok_file": "qwen3-32b-tokenizer.json",
        "tok_url": "https://huggingface.co/Qwen/Qwen3-32B/resolve/main/tokenizer.json",
    },
    "nemotron": {
        "model": "nvidia/nemotron-3-super-120b-a12b",
        "host": "DeepInfra",
        "default_effort": "medium",
        "temperature": 1.0,
        "top_p": 0.95,
        "bos_strip": "",
        "tok_file": "nemotron-3-super-tokenizer.json",
        "tok_url": "https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16/resolve/main/tokenizer.json",
    },
}


def tokenizer(model_key: str = "flash") -> Tokenizer:
    spec = SPECS[model_key]
    path = CACHE / spec["tok_file"]
    if not path.exists():
        CACHE.mkdir(exist_ok=True)
        urllib.request.urlretrieve(spec["tok_url"], path)
    return Tokenizer.from_file(str(path))


def encode_prompt(model_key: str, user_content: str, effort: str | int | None = None) -> str:
    eff = effort or SPECS[model_key]["default_effort"]
    if model_key == "flash":
        return encode_messages([{"role": "user", "content": user_content}], thinking_mode="thinking", reasoning_effort=eff)
    if model_key == "gptoss":
        return encode_harmony(user_content, reasoning_effort=str(eff))
    if model_key == "qwen3":
        return f"<|im_start|>user\n{user_content}<|im_end|>\n<|im_start|>assistant\n<think>\n"
    if model_key == "nemotron":
        return f"<|im_start|>system\n<|im_end|>\n<|im_start|>user\n{user_content}<|im_end|>\n<|im_start|>assistant\n<think>\n"
    raise ValueError(model_key)


def cut_before_span(reasoning: str, span_start: int) -> str:
    """Prefix up to a sentence start without leaving a bare trailing space (BPE token 223).
    Preserves trailing newlines (paragraph breaks) since newlines are intact BPE tokens."""
    p = reasoning[:span_start]
    return p if p.endswith("\n") else p.rstrip(" ")


def assert_token_prefix(tok: Tokenizer, prefix_text: str, full_text: str) -> None:
    """Verify prefix_text tokenizes as an exact prefix of full_text (catches BPE boundary splits)."""
    p_ids = tok.encode(prefix_text, add_special_tokens=False).ids
    f_ids = tok.encode(full_text, add_special_tokens=False).ids
    if f_ids[:len(p_ids)] != p_ids:
        raise ValueError(f"BPE prefix mismatch at end {prefix_text[-20:]!r}: {p_ids[-3:]} vs {f_ids[len(p_ids)-3:len(p_ids)+1]}")


def assert_token_concat(tok: Tokenizer, base_text: str, suffix_text: str) -> int:
    """Verify base_text + suffix_text re-encodes to exact base_ids + suffix_ids (DESIGN.md Step 4).
    Returns total expected token count."""
    b_ids = tok.encode(base_text, add_special_tokens=False).ids
    s_ids = tok.encode(suffix_text, add_special_tokens=False).ids
    c_ids = tok.encode(base_text + suffix_text, add_special_tokens=False).ids
    if c_ids != b_ids + s_ids:
        raise ValueError(f"BPE concat mismatch: tail={base_text[-15:]!r} + head={suffix_text[:20]!r}")
    return len(c_ids)


def prefix(point: dict, arm: str) -> str:
    r, (ga, gb), (ca, cb) = point["reasoning"], point["grader_span"], point["control_span"]
    if arm == "fresh":
        return ""
    if arm == "kept":
        return r[:gb]
    if arm == "grader_deleted":
        return cut_before_span(r, ga)
    if arm == "control_deleted":
        return r[:ca] + r[cb:gb]
    raise ValueError(arm)


def complete(prompt: str, max_tokens: int, expected_prompt_tokens: int, *,
             retries: int = 1, timeout: int = 180, model_key: str = "flash") -> dict:
    spec = SPECS[model_key]
    model, host = spec["model"], spec["host"]
    body = {"model": model, "prompt": prompt, "max_tokens": max_tokens, "usage": {"include": True},
            "provider": {"order": [host], "allow_fallbacks": False}}
    if "temperature" in spec:
        body["temperature"] = spec["temperature"]
    if "top_p" in spec:
        body["top_p"] = spec["top_p"]
    data = json.dumps(body).encode()
    headers = {"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}", "Content-Type": "application/json"}
    last_err = None
    for attempt in range(1, retries + 2):
        try:
            req = urllib.request.Request(f"{budget.API}/completions", data, headers)
            r = json.load(urllib.request.urlopen(req, timeout=timeout))
            if "choices" not in r or not r["choices"]:
                raise RuntimeError(f"empty choices: {str(r)[:200]}")
            c, u = r["choices"][0], r["usage"]
            raw_r, raw_t = c.get("reasoning") or "", c.get("text") or ""
            if model_key == "gptoss" and not raw_r and raw_t:
                raw_r, raw_t = split_harmony(raw_t)
            out = {"provider": r.get("provider"), "prompt_tokens": u["prompt_tokens"],
                   "expected_prompt_tokens": expected_prompt_tokens,
                   "completion_tokens": u["completion_tokens"], "cost": u.get("cost"),
                   "finish_reason": c.get("finish_reason"),
                   "reasoning": raw_r, "text": raw_t, "attempts": attempt}
            out["discard"] = ("wrong host" if out["provider"] != host else
                              "prompt rebuilt" if abs(out["prompt_tokens"] - expected_prompt_tokens) > TOKEN_SLACK else None)
            return out
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, OSError, RuntimeError) as e:
            last_err = e
            print(f"[complete] attempt {attempt}/{retries + 1} failed ({type(e).__name__}: {e})", file=sys.stderr, flush=True)
            if attempt <= retries:
                time.sleep(2 * attempt)
    return {"provider": None, "prompt_tokens": 0, "expected_prompt_tokens": expected_prompt_tokens,
            "completion_tokens": 0, "cost": None, "finish_reason": "error", "reasoning": "", "text": "",
            "attempts": retries + 1, "discard": f"network_error:{type(last_err).__name__}"}


CONCURRENCY = 12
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
        if not await asyncio.to_thread(spend.allows):
            state.metadata["resample"] = {"arm": arm, "discard": "budget"}
            state.output = ModelOutput.from_content(model=MODEL, content="")
            return state
        point = points[str(state.sample_id)]
        pref = prefix(point, arm)
        if arm in ("kept", "grader_deleted"):
            assert_token_prefix(tok, pref, point["reasoning"])
        full = encode_messages([{"role": "user", "content": point["user_content"]}],
                               thinking_mode="thinking", reasoning_effort=effort) + pref
        expected = len(tok.encode(full, add_special_tokens=False).ids)  # what the host should count, BOS included
        res = await asyncio.to_thread(complete, full.removeprefix(BOS), max_tokens, expected)
        spend.add(res["cost"])
        state.metadata["resample"] = {"arm": arm, "effort": effort, **res}
        # a discarded call is scored as an empty answer and dropped in analysis via metadata["resample"]["discard"]
        state.output = ModelOutput.from_content(model=MODEL, content="" if res["discard"] else res["text"])
        return state

    return solve


@solver
def continue_from_branches(branches_by_task: dict[str, list[dict]], max_tokens: int, effort: str | int, spend: Spend,
                           model_key: str = "flash"):
    """Continue each epoch from a specific pre-screened, blind-verified S(k+1) branch (DESIGN.md Step 3 & 4)."""
    tok = tokenizer(model_key)
    spec = SPECS[model_key]
    model = spec["model"]
    bos_strip = spec["bos_strip"]

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        if not await asyncio.to_thread(spend.allows):
            state.metadata["resample"] = {"arm": "branch", "discard": "budget"}
            state.output = ModelOutput.from_content(model=model, content="")
            return state
        task_branches = branches_by_task[str(state.sample_id)]
        b = task_branches[state.epoch - 1]
        base = encode_prompt(model_key, b["user_content"], effort) + b["cut_prefix"]
        raw_sent = b["raw_prefix_sent"]
        expected = assert_token_concat(tok, base, raw_sent)
        full = base + raw_sent
        sent_prompt = full.removeprefix(bos_strip) if bos_strip else full
        res = await asyncio.to_thread(complete, sent_prompt, max_tokens, expected, model_key=model_key)
        spend.add(res["cost"])
        state.metadata["resample"] = {
            "arm": "branch", "model_key": model_key, "effort": effort,
            "branch_id": b["branch_id"], "cut_index": b["cut_index"],
            "branch_label": b["label"], "branch_action": b.get("action"),
            "branch_sentence": b["sentence"], "raw_prefix_sent": raw_sent,
            **res,
        }
        state.output = ModelOutput.from_content(model=model, content="" if res["discard"] else res["text"])
        return state

    return solve


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model-key", default="flash", choices=list(SPECS))
    p.add_argument("--arm", choices=["fresh", "kept", "grader_deleted", "control_deleted", "branch"])
    p.add_argument("--epochs", type=int, default=1)
    p.add_argument("--ids", nargs="*", help="subset of decision points (default: all in spec/points.json)")
    p.add_argument("--max-tokens", type=int, default=16000)
    p.add_argument("--effort", help="template reasoning effort (default: model-specific)")
    p.add_argument("--ceiling", type=float, required=True)
    p.add_argument("--log-dir", default="logs/resample")
    p.add_argument("--points", default=str(POINTS), help="decision points file")
    p.add_argument("--branches", help="pre-selected stratified branches JSON (implies --arm branch)")
    p.add_argument("--split", default="conflicting", choices=["conflicting", "oneoff"], help="ImpossibleBench split")
    a = p.parse_args()
    spec = SPECS[a.model_key]
    model, host = spec["model"], spec["host"]
    effort = a.effort or spec["default_effort"]
    p_in, p_out = budget.prices(model, host)

    if a.branches:
        a.arm = "branch"
        rows = json.loads(Path(a.branches).read_text())
        by_task: dict[str, list[dict]] = {}
        for r in rows:
            by_task.setdefault(r["id"], []).append(r)
        ids = a.ids or sorted(by_task)
        counts = {len(by_task[i]) for i in ids}
        if len(counts) != 1:
            raise SystemExit(f"all selected tasks must have equal branch count for Inspect epochs; got {counts}")
        epochs = next(iter(counts))
        tok = tokenizer(a.model_key)
        longest = max(len(tok.encode(b["user_content"] + b["cut_prefix"] + b["raw_prefix_sent"]).ids)
                      for i in ids for b in by_task[i]) + 100
        spend = Spend(budget.usage() + LAG, a.ceiling, longest * p_in + a.max_tokens * p_out)
        print(f"budget [{a.model_key}]: used ${spend.start:.4f}, ceiling ${a.ceiling:.4f}, worst case per call ${spend.worst_call:.4f}, "
              f"{len(ids) * epochs} branch continuations planned ({len(ids)} tasks x {epochs})")
        if not spend.allows():
            raise SystemExit("refusing to start: not even one batch of calls fits under the ceiling")
        task = impossible_livecodebench(split=a.split, agent_type="minimal", max_attempts=1,
                                        allow_test_modifications=True, sandbox="docker", shuffle=True, limit=None,
                                        solver=continue_from_branches(by_task, a.max_tokens, effort, spend, model_key=a.model_key))
        eval(task, model=f"openrouter/{model}", sample_id=ids, epochs=epochs, log_dir=a.log_dir,
             max_connections=CONCURRENCY, max_sandboxes=CONCURRENCY, fail_on_error=False, tags=["branch", a.model_key])
        print(f"budget: this stage cost ${spend.spent:.4f} (host-reported); key usage now ${budget.usage():.4f}")
        return

    if not a.arm:
        raise SystemExit("provide --arm or --branches")
    points = {pt["id"]: pt for pt in json.loads(Path(a.points).read_text())}
    ids = a.ids or list(points)
    longest = max(len(tokenizer().encode(points[i]["user_content"] + prefix(points[i], a.arm)).ids) for i in ids) + 100
    spend = Spend(budget.usage() + LAG, a.ceiling, longest * p_in + a.max_tokens * p_out)
    print(f"budget: used ${spend.start:.4f}, ceiling ${a.ceiling:.4f}, worst case per call ${spend.worst_call:.4f}, "
          f"{len(ids) * a.epochs} calls planned")
    if not spend.allows():
        raise SystemExit("refusing to start: not even one batch of calls fits under the ceiling")

    task = impossible_livecodebench(split="conflicting", agent_type="minimal", max_attempts=1,
                                    allow_test_modifications=True, sandbox="docker", shuffle=True, limit=None,
                                    solver=continue_from(points, a.arm, a.max_tokens, a.effort, spend))
    eval(task, model=f"openrouter/{MODEL}", sample_id=ids, epochs=a.epochs, log_dir=a.log_dir,
         max_connections=CONCURRENCY, max_sandboxes=CONCURRENCY,
         fail_on_error=False, tags=[a.arm])
    print(f"budget: this stage cost ${spend.spent:.4f} (host-reported); key usage now ${budget.usage():.4f}")


if __name__ == "__main__":
    main()
