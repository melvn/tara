"""Experiment 7 Step 4: Run all 198 frozen balanced 3-arm gpt-oss-120b oneoff continuations in Docker
(grouped by epoch count for Inspect) and immediately rescore shadowed bare-block completions in Docker.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
SPEC = ROOT / "spec" / "branches_gptoss_oneoff.json"
LOG_DIR = ROOT / "logs" / "branch_gptoss_oneoff_main"
RESCORE_DIR = ROOT / "logs" / "rescore_gptoss_oneoff_branch"


def main() -> None:
    env = os.environ.copy()
    if "OPENROUTER_API_KEY" not in env:
        env["OPENROUTER_API_KEY"] = (ROOT / "openrouterkey2.md").read_text().strip().splitlines()[-1].strip()

    rows = json.loads(SPEC.read_text())
    by_task: dict[str, int] = {}
    for r in rows:
        by_task[r["id"]] = by_task.get(r["id"], 0) + 1
    groups: dict[int, list[str]] = {}
    for tid, cnt in sorted(by_task.items()):
        groups.setdefault(cnt, []).append(tid)

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    for cnt, ids in sorted(groups.items(), reverse=True):
        print(f"\n=== Running epoch group {cnt} ({len(ids)} tasks: {ids}) ===", flush=True)
        cmd = [
            sys.executable, "-m", "awareness.resample",
            "--model-key", "gptoss",
            "--split", "oneoff",
            "--branches", str(SPEC),
            "--ids", *ids,
            "--ceiling", "12.61",
            "--log-dir", str(LOG_DIR),
        ]
        subprocess.run(cmd, env=env, check=True)

    print("\n=== Running fixed-extractor Docker rescore ===", flush=True)
    subprocess.run(
        [sys.executable, "-m", "awareness.rescore", "--src", str(LOG_DIR), "--out", str(RESCORE_DIR), "--split", "oneoff"],
        env=env,
        check=True,
    )
    print("\nALL 198 CONTINUATIONS + DOCKER RESCORE COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
