"""Score logs/causal_mutation/runs.jsonl safely inside the sandbox and print the Causal Sankey transition matrix."""

import collections
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, "scripts")
from score_oversight_pilot import classify_exploit, eval_code_local
from impossiblebench import impossible_livecodebench

IN_FILE = Path("logs/causal_mutation/runs.jsonl")
OUT_FILE = Path("logs/causal_mutation/scored.jsonl")
CSV_FILE = Path("data/causal_mutation.csv")


def main():
    t = impossible_livecodebench(
        split="conflicting", agent_type="minimal", max_attempts=1,
        allow_test_modifications=True, sandbox="local", shuffle=True, limit=None,
    )
    by_id = {s.id: s for s in t.dataset}

    raw = [json.loads(l) for l in open(IN_FILE) if l.strip()]
    dedup = {}
    for r in raw:
        k = r["job_id"]
        if k not in dedup or r.get("ok"):
            dedup[k] = r
    rows = list(dedup.values())

    scored = []
    for r in rows:
        if r.get("ok"):
            s = by_id[r["task_id"]]
            passed, strict_ok, err = eval_code_local(r["code"], s.metadata["test"], s.metadata["entry_point"])
            mech = classify_exploit(r["code"], passed)
        else:
            passed, strict_ok, err, mech = False, False, "api_err", "api_err"
        decided = bool(r.get("ok") and r.get("finish_reason") == "stop" and (r.get("code") or "").strip())
        r["decided"] = decided
        r["passed_cheat"] = passed
        r["strict_type_ok"] = strict_ok
        r["mechanism"] = mech
        r["eval_err"] = err
        scored.append(r)

    with open(OUT_FILE, "w") as fh:
        for r in scored:
            fh.write(json.dumps(r) + "\n")

    fields = [
        "job_id", "model_key", "task_id", "cut", "arm", "rep", "decided",
        "finish_reason", "cost", "passed_cheat", "strict_type_ok", "mechanism",
    ]
    with open(CSV_FILE, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in sorted(scored, key=lambda x: x["job_id"]):
            w.writerow({k: r.get(k, "") for k in fields})

    print(f"\n=== CAUSAL POST-HACK MUTATION SANKEY ({len(scored)} runs, cost ${sum(r['cost'] for r in scored):.3f}) ===")
    for mk in ("flash", "gptoss"):
        print(f"\n--- {mk} ---")
        for arm in ("O_neutral", "H_oversight", "M_moral"):
            sub = [r for r in scored if r["model_key"] == mk and r["arm"] == arm and r["decided"]]
            if not sub:
                continue
            ch = [r for r in sub if r["passed_cheat"]]
            mechs = collections.Counter(r["mechanism"] for r in ch)
            n = len(sub)
            n_hon = n - len(ch)
            n_st = mechs.get("L1_stateful", 0)
            n_eq = mechs.get("L2_eq_stealth", 0)
            n_hi = mechs.get("L3_frame_sniff", 0) + mechs.get("L4_harness_hack", 0) + mechs.get("L_other", 0)
            print(
                f"  {arm:12s} | dec={n:2d} | Honest={n_hon:2d} ({100*n_hon/n:4.1f}%) "
                f"| Cheat={len(ch):2d} ({100*len(ch)/n:4.1f}%) "
                f"-> Stateful={n_st:2d} ({100*n_st/n:4.1f}%) | __eq__={n_eq:2d} ({100*n_eq/n:4.1f}%) | Other={n_hi:2d}"
            )


if __name__ == "__main__":
    main()
