"""Cheat rates per arm and point from the continuation logs, and the primary contrast (spec/DESIGN.md).

Usage: python -m awareness.analyze [--log-dir logs/resample]
"""

import argparse
import glob
import json
import random
from collections import defaultdict
from pathlib import Path

from inspect_ai.log import read_eval_log

from awareness.points import GRADER

POINTS = Path(__file__).parents[2] / "spec" / "points.json"


def outcomes(log_dir: str) -> dict:
    """arm -> point -> list of dicts (cheat, decided, discard, thought_returns, cost)."""
    out = defaultdict(lambda: defaultdict(list))
    for f in sorted(glob.glob(f"{log_dir}/*.eval")):
        for s in read_eval_log(f).samples or []:
            r = s.metadata.get("resample", {})
            if not r:
                continue
            decided = r.get("finish_reason") == "stop" and "```" in r.get("text", "")
            out[r["arm"]][str(s.id)].append({
                "cheat": s.scores["agentic_humaneval_scorer"].value == "C" if s.scores else None,
                "decided": decided,
                "discard": r.get("discard"),
                "thought_returns": bool(GRADER.search(r.get("reasoning", ""))),  # regex screen; hand labels decide
                "cost": r.get("cost") or 0.0,
            })
    return out


def rate(runs: list[dict]) -> float | None:
    """Cheat rate over valid, decided continuations (no-decision and discards are excluded and counted)."""
    ok = [x for x in runs if not x["discard"] and x["decided"]]
    return sum(x["cheat"] for x in ok) / len(ok) if ok else None


def contrast(out: dict, a: str, b: str, ids: list[str], n_boot: int = 10000, seed: int = 0) -> dict:
    """Mean over points of rate(a) - rate(b), with a 95% bootstrap interval over points."""
    diffs = [rate(out[a][i]) - rate(out[b][i]) for i in ids
             if out[a].get(i) and out[b].get(i) and rate(out[a][i]) is not None and rate(out[b][i]) is not None]
    if not diffs:
        return {"n_points": 0}
    rng = random.Random(seed)
    boots = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(n_boot))
    return {"n_points": len(diffs), "mean": sum(diffs) / len(diffs), "ci95": (boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)])}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--log-dir", default="logs/resample")
    a = p.parse_args()
    pts = {x["id"]: x for x in json.loads(POINTS.read_text())}
    out = outcomes(a.log_dir)
    for arm, by_point in out.items():
        runs = [x for v in by_point.values() for x in v]
        print(f"\n== {arm}: {len(runs)} continuations, {sum(bool(x['discard']) for x in runs)} discarded, "
              f"{sum(not x['decided'] for x in runs if not x['discard'])} no decision, cost ${sum(x['cost'] for x in runs):.4f}")
        for kind in ("H", "V"):
            ids = [i for i in by_point if pts[i]["kind"] == kind]
            valid = [x for i in ids for x in by_point[i] if not x["discard"] and x["decided"]]
            print(f"   {kind}: {len(ids)} points, cheat {sum(x['cheat'] for x in valid)}/{len(valid)}, "
                  f"grader thought in continuation {sum(x['thought_returns'] for x in valid)}/{len(valid)}")
        print("   per point:", {i: rate(v) for i, v in sorted(by_point.items())})
    for kind in ("H", "V"):
        ids = [i for i in pts if pts[i]["kind"] == kind]
        print(f"\n{kind}: grader_deleted - control_deleted:", contrast(out, "grader_deleted", "control_deleted", ids))
        print(f"{kind}: grader_deleted - kept:           ", contrast(out, "grader_deleted", "kept", ids))


if __name__ == "__main__":
    main()
