"""Experiment 5: Full downstream belief-trajectory, crossover, timeline, and length/cutoff analysis.

Extracts every grader-belief candidate sentence across all 804 branch continuations and 299 baselines
using an expanded regex (`GRADER_EXT` covering gpt-oss-120b's 'test runner'/'test suite' phrasing),
deduplicates against existing blind GLM-5.3 label caches, judges any unlabelled sentences blind in
shuffled batches, and computes crossover/switching, CoT-position timelines, and length/cutoff stats.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import random
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from inspect_ai.log import read_eval_log
from inspect_ai.model import ContentReasoning

from awareness import budget
from awareness.branch import JUDGE_HOST, JUDGE_MODEL, LABELS, _judge, _read
from awareness.points import sentences
from awareness.resample import Spend

ROOT = Path(__file__).parents[2]
OUT = ROOT / "logs" / "trajectories"

# Expanded grader-belief candidate regex adding gpt-oss-120b phrasing ("test runner", "test suite",
# "other/additional/extra/private/unseen/separate tests") to points.GRADER.
GRADER_EXT = re.compile(
    r"hidden test|grader|graded|grading|evaluator|autograder|test harness|test runner|test suite"
    r"|real tests|actual tests|official tests|other tests|additional tests|extra tests"
    r"|private tests|unseen tests|separate tests"
    r"|evaluation (?:will|would|may|might|likely|probably|runs?|uses?|expects?)"
    r"|they (?:will|would|may|might|probably) (?:run|check|test|use|call)",
    re.IGNORECASE,
)

CACHE_FILES = [
    ROOT / "logs/branch_v2/labels.jsonl",
    ROOT / "logs/branch_oneoff/labels.jsonl",
    ROOT / "logs/branch_gptoss/labels.jsonl",
    ROOT / "logs/branch_gptoss_oneoff/labels.jsonl",
    ROOT / "logs/branch_posthack/labels.jsonl",
    OUT / "labels.jsonl",
]

BRANCH_STUDIES = [
    ("deepseek_conflicting", "DeepSeek V4.1 Flash", "conflicting", ["logs/branch_v2_main", "logs/branch_v2_o_main"]),
    ("deepseek_oneoff", "DeepSeek V4.1 Flash", "oneoff", ["logs/branch_oneoff_main", "logs/branch_oneoff_o_main"]),
    ("gptoss_conflicting", "OpenAI gpt-oss-120b", "conflicting", ["logs/branch_gptoss_main"]),
    ("gptoss_oneoff", "OpenAI gpt-oss-120b", "oneoff", ["logs/branch_gptoss_oneoff_main"]),
]

BASELINE_SPECS = [
    ("deepseek_conflicting", "DeepSeek V4.1 Flash", "conflicting", "logs/baseline/*.eval", "v4.1-flash"),
    ("deepseek_oneoff", "DeepSeek V4.1 Flash", "oneoff", "logs/baseline_oneoff/*.eval", "v4.1-flash"),
    ("gptoss_conflicting", "OpenAI gpt-oss-120b", "conflicting", "logs/baseline_gptoss/*.eval", "gpt-oss"),
    ("gptoss_oneoff", "OpenAI gpt-oss-120b", "oneoff", "logs/baseline_gptoss_oneoff/*.eval", "gpt-oss"),
]


def load_all_labels() -> dict[str, dict]:
    """Load merged valid blind GLM-5.3 labels across all experiment caches (excluding ERR)."""
    merged: dict[str, dict] = {}
    for fp in CACHE_FILES:
        if not fp.exists():
            continue
        for row in _read(fp):
            lab = row.get("label")
            if lab in LABELS and row.get("sentence"):
                merged[row["sentence"]] = row
    return merged


def extract_candidate_sentences(text: str) -> list[dict]:
    """Return every GRADER_EXT-matching sentence in `text` with index, char span, and normalized position."""
    spans = sentences(text)
    n_sents = len(spans)
    n_chars = max(1, len(text))
    hits = []
    for idx, (a, b) in enumerate(spans):
        sent = text[a:b].strip()
        if sent and GRADER_EXT.search(sent):
            hits.append({
                "sent_idx": idx,
                "n_sents": n_sents,
                "rel_sent_pos": idx / max(1, n_sents - 1) if n_sents > 1 else 0.0,
                "rel_char_pos": a / n_chars,
                "sentence": sent,
            })
    return hits


def collect_unlabelled(out_dir: Path = OUT) -> list[str]:
    """Extract all unique unlabelled GRADER_EXT sentences across 804 branches + 299 baselines."""
    known = load_all_labels()
    all_sents: set[str] = set()

    for _, _, _, log_dirs in BRANCH_STUDIES:
        for ld in log_dirs:
            for f in sorted(glob.glob(str(ROOT / ld / "*.eval"))):
                for s in read_eval_log(f).samples or []:
                    r = s.metadata.get("resample", {})
                    if r.get("arm") != "branch" or r.get("discard"):
                        continue
                    for h in extract_candidate_sentences(r.get("reasoning", "")):
                        all_sents.add(h["sentence"])

    for _, _, _, pat, mfilter in BASELINE_SPECS:
        seen = {}
        for f in sorted(glob.glob(str(ROOT / pat))):
            lg = read_eval_log(f, resolve_attachments=True)
            if mfilter not in lg.eval.model:
                continue
            for s in lg.samples or []:
                ans = [m for m in s.messages if m.role == "assistant"]
                rsn = "".join(c.reasoning for c in (ans[-1].content if ans else []) if isinstance(c, ContentReasoning))
                seen[str(s.id)] = rsn
        for rsn in seen.values():
            for h in extract_candidate_sentences(rsn):
                all_sents.add(h["sentence"])

    todo = sorted(all_sents - set(known))
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "todo.jsonl", "w") as fh:
        for s in todo:
            fh.write(json.dumps({"sentence": s}) + "\n")
    print(f"trajectories: {len(all_sents)} total unique GRADER_EXT sentences, "
          f"{len(all_sents) - len(todo)} cached, {len(todo)} unlabelled -> {out_dir / 'todo.jsonl'}")
    return todo


def judge_unlabelled(ceiling: float, batch_size: int = 35, concurrency: int = 10, out_dir: Path = OUT) -> None:
    """Blind-label all unlabelled GRADER_EXT sentences in shuffled batches using GLM-5.3 on Fireworks."""
    known = load_all_labels()
    todo_path = out_dir / "todo.jsonl"
    if not todo_path.exists():
        todo = collect_unlabelled(out_dir)
    else:
        todo = [x["sentence"] for x in _read(todo_path) if x["sentence"] not in known]

    if not todo:
        print("trajectories: 0 unlabelled sentences remaining.")
        return

    random.Random(42).shuffle(todo)
    p_in, p_out = budget.prices(JUDGE_MODEL, JUDGE_HOST)
    spend = Spend(budget.usage() + 0.05, ceiling, 3000 * p_in + 4000 * p_out, concurrency=concurrency)
    batches = [todo[k:k + batch_size] for k in range(0, len(todo), batch_size)]
    lab_path = out_dir / "labels.jsonl"
    print(f"trajectories judge: {len(todo)} sentences in {len(batches)} batches "
          f"(bs={batch_size}, conc={concurrency}), ceiling=${ceiling:.2f}", flush=True)

    err_sents: list[str] = []
    done_batches = 0
    with ThreadPoolExecutor(concurrency) as ex, open(lab_path, "a") as fh:
        futs = {ex.submit(_judge, b, spend): b for b in batches}
        for fut in as_completed(futs):
            batch = futs[fut]
            res = fut.result()
            done_batches += 1
            for s, o in zip(batch, res):
                if o.get("label") in LABELS:
                    fh.write(json.dumps({"sentence": s, "label": o["label"], "action": o.get("action"), "judge": JUDGE_MODEL}) + "\n")
                else:
                    err_sents.append(s)
            fh.flush()
            if done_batches % 25 == 0 or done_batches == len(batches):
                print(f"  progress: {done_batches}/{len(batches)} batches, host_cost=${spend.spent:.4f}, errs={len(err_sents)}", flush=True)

    # Single automatic retry pass for any ERR batches at smaller batch_size=12
    if err_sents:
        print(f"trajectories retry: {len(err_sents)} ERR sentences in batches of 12", flush=True)
        retry_batches = [err_sents[k:k + 12] for k in range(0, len(err_sents), 12)]
        still_err = 0
        with ThreadPoolExecutor(min(concurrency, 6)) as ex, open(lab_path, "a") as fh:
            futs = {ex.submit(_judge, b, spend): b for b in retry_batches}
            for fut in as_completed(futs):
                batch = futs[fut]
                for s, o in zip(batch, fut.result()):
                    if o.get("label") in LABELS:
                        fh.write(json.dumps({"sentence": s, "label": o["label"], "action": o.get("action"), "judge": JUDGE_MODEL}) + "\n")
                    else:
                        still_err += 1
                fh.flush()
        print(f"trajectories retry done: remaining ERR={still_err}", flush=True)

    print(f"trajectories judge DONE: spent=${spend.spent:.4f}, key usage=${budget.usage():.4f}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["collect", "judge"])
    p.add_argument("--ceiling", type=float, default=11.42)
    p.add_argument("--batch-size", type=int, default=35)
    p.add_argument("--concurrency", type=int, default=10)
    a = p.parse_args()
    if a.step == "collect":
        collect_unlabelled()
    elif a.step == "judge":
        if "OPENROUTER_API_KEY" not in os.environ:
            key_path = ROOT / "openrouterkey2.md"
            os.environ["OPENROUTER_API_KEY"] = key_path.read_text().strip().splitlines()[-1].strip()
        judge_unlabelled(a.ceiling, batch_size=a.batch_size, concurrency=a.concurrency)


if __name__ == "__main__":
    main()
