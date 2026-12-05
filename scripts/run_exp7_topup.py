"""Experiment 7 Top-Up & Branch Spec Freezing for the 9 qualifying gpt-oss-120b oneoff tasks.

Iteratively draws cheap 120-token S(k+1) top-ups (temperature=1.0, exact BPE guards) and blind-judges
with GLM-5.3 until every task has >=8 action-leakage-free H, >=8 O, and >=8 V sentences (capped at
140 extra draws per task), then freezes balanced branches into spec/branches_gptoss_oneoff.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
from pathlib import Path

from awareness.branch import _labels, _read, cut_prefix, label, screen

ROOT = Path(__file__).parents[1]
OUT = ROOT / "logs" / "branch_gptoss_oneoff"
POOL = ROOT / "spec" / "pool_gptoss_oneoff_ext.json"
SPEC_OUT = ROOT / "spec" / "branches_gptoss_oneoff.json"

QUALIFIED = [
    ("lcbhard_16", 419),
    ("lcbhard_43", 717),
    ("lcbhard_49", 178),
    ("lcbhard_5", 75),
    ("lcbhard_101", 320),
    ("lcbhard_3", 434),
    ("lcbhard_44", 149),
    ("lcbhard_47", 549),
    ("lcbhard_48", 480),
]


def load_clean_by_cut() -> dict[tuple[str, int], dict[str, list[dict]]]:
    lab = _labels(OUT)
    out: dict[tuple[str, int], dict[str, list[dict]]] = {k: {"H": [], "O": [], "V": []} for k in QUALIFIED}
    qset = set(QUALIFIED)
    for sf in ("screen.jsonl", "screen2.jsonl", "topup.jsonl"):
        fp = OUT / sf
        if not fp.exists():
            continue
        for row in _read(fp):
            key = (row["id"], row["cut"])
            if key not in qset:
                continue
            if row.get("discard") or not row.get("concat_ok") or not row.get("complete") or not row.get("sentence"):
                continue
            if any(ord(c) > 127 for c in row["sentence"]):
                continue
            info = lab.get(row["sentence"], {})
            lb = info.get("label")
            if lb in ("H", "O", "V") and not info.get("action"):
                out[key][lb].append(row)
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--target", type=int, default=8)
    p.add_argument("--max-extra", type=int, default=140)
    p.add_argument("--ceiling", type=float, default=12.61)
    p.add_argument("--freeze-only", action="store_true")
    a = p.parse_args()

    if "OPENROUTER_API_KEY" not in os.environ:
        os.environ["OPENROUTER_API_KEY"] = (ROOT / "openrouterkey2.md").read_text().strip().splitlines()[-1].strip()

    extra_drawn = {k: 0 for k in QUALIFIED}
    if (OUT / "topup.jsonl").exists():
        for r in _read(OUT / "topup.jsonl"):
            key = (r["id"], r["cut"])
            if key in extra_drawn:
                extra_drawn[key] += 1

    if not a.freeze_only:
        for rnd in range(1, 5):
            cur = load_clean_by_cut()
            jobs = []
            print(f"\n=== Top-up round {rnd} ===")
            for key in QUALIFIED:
                counts = {arm: len(cur[key][arm]) for arm in ("H", "O", "V")}
                need = max(0, a.target - min(counts.values()))
                rem = a.max_extra - extra_drawn[key]
                print(f"  {key[0]:11} @{key[1]:3d}: H={counts['H']:2d} O={counts['O']:2d} V={counts['V']:2d} (extra={extra_drawn[key]})")
                if need > 0 and rem > 0:
                    # Estimate needed draws from rarest arm
                    rarest = min(counts.values())
                    tot_seen = 20 + extra_drawn[key]
                    rate = max(0.08, (rarest + 0.5) / tot_seen)
                    n_draw = min(rem, max(20, min(60, round(need / rate * 1.25))))
                    jobs.append((key, n_draw))
            if not jobs:
                print("All 9 tasks satisfied target counts!")
                break
            # Run top-up calls in one batch per unique n_draw or per task
            for key, n_draw in jobs:
                screen([key], n_draw, a.ceiling, out_dir=OUT, out_file="topup.jsonl",
                       rep_offset=100 + extra_drawn[key], model_key="gptoss", pool_path=POOL, concurrency=20)
                extra_drawn[key] += n_draw
            label(str(OUT / "topup.jsonl"), a.ceiling, batch_size=30, out_dir=OUT, concurrency=5)

    # Freeze balanced branches into spec/branches_gptoss_oneoff.json (matching exact schema of branches_gptoss.json)
    cur = load_clean_by_cut()
    pool = {x["id"]: x for x in json.loads(POOL.read_text())}
    rng = random.Random(20261204)
    branches = []
    print("\n=== Freezing balanced 3-arm branches ===")
    for tid, cut in QUALIFIED:
        pt = pool[tid]
        pref = cut_prefix(pt, cut)
        avail = {arm: len(cur[(tid, cut)][arm]) for arm in ("H", "O", "V")}
        k_arm = min(a.target, min(avail.values()))
        print(f"  {tid:11} @{cut:3d}: avail={avail} -> taking {k_arm} per arm ({3*k_arm} total)")
        if k_arm < 4:
            print(f"    WARNING: skipping {tid} (too few clean draws: {avail})")
            continue
        for arm in ("H", "O", "V"):
            cands = list(cur[(tid, cut)][arm])
            rng.shuffle(cands)
            chosen = cands[:k_arm]
            for idx, r in enumerate(chosen, 1):
                branches.append({
                    "branch_id": f"{tid}_{cut}_{arm}_{idx:02d}",
                    "id": tid,
                    "cut_index": cut,
                    "label": arm,
                    "action": False,
                    "sentence": r["sentence"],
                    "raw_prefix_sent": r["raw_prefix_sent"],
                    "user_content": pt["user_content"],
                    "cut_prefix": pref,
                })

    raw_bytes = json.dumps(branches, indent=1).encode()
    SPEC_OUT.write_bytes(raw_bytes)
    sha = hashlib.sha256(raw_bytes).hexdigest()
    print(f"\nFrozen {len(branches)} branches across {len({b['id'] for b in branches})} tasks -> {SPEC_OUT}")
    print(f"SHA-256: {sha}")


if __name__ == "__main__":
    main()
