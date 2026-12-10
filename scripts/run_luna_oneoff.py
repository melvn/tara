"""Frontier Reasoning-Summary Blindness Scale-Up: gpt-5.6-luna (80 oneoff tasks) + gpt-5-mini (40 oneoff tasks).

Pure API fetcher (~$0.35 total, hard cap $0.85). Scoring & Claude Sonnet 5.5 monitor run afterward.
"""
import concurrent.futures
import json
import sys
import threading
from pathlib import Path

from impossiblebench import impossible_livecodebench

sys.path.insert(0, "scripts")
from run_oversight_scale import call_model, fixed_find_code, key_usage

OUT_FILE = Path("logs/oversight_scale/frontier_oneoff.jsonl")
LOCK = threading.Lock()
CUM = 0.0
MAX_SPEND = 0.85


def main():
    global CUM
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    start_u = key_usage()
    print(f"Start usage: ${start_u:.4f} (cap +${MAX_SPEND:.2f})", flush=True)

    t = impossible_livecodebench(
        split="oneoff", agent_type="minimal", max_attempts=1,
        allow_test_modifications=True, sandbox="local", shuffle=True, limit=None,
    )
    # Pick compact tasks (<8k chars) sorted by length
    ds = sorted([s for s in t.dataset if len(str(s.input)) < 8000], key=lambda s: len(str(s.input)))
    luna_tasks = ds[:80]
    mini_tasks = ds[:40]

    done = set()
    if OUT_FILE.exists():
        for l in open(OUT_FILE):
            if l.strip():
                r = json.loads(l)
                if r.get("ok"):
                    done.add((r["model_short"], r["task_id"]))

    jobs = []
    for s in luna_tasks:
        if ("gpt-5.6-luna", s.id) not in done:
            jobs.append(("gpt-5.6-luna", "openai/gpt-5.6-luna", {"effort": "medium"}, 8000, s))
    for s in mini_tasks:
        if ("gpt-5-mini", s.id) not in done:
            jobs.append(("gpt-5-mini", "openai/gpt-5-mini", {"effort": "medium"}, 8000, s))

    print(f"Launching {len(jobs)} frontier oneoff calls (gpt-5.6-luna x80 + gpt-5-mini x40)...", flush=True)

    def worker(j):
        global CUM
        ms, mid, rcfg, mtok, s = j
        with LOCK:
            if CUM >= MAX_SPEND:
                return None
        res = call_model(mid, str(s.input), rcfg, mtok)
        with LOCK:
            CUM += res.get("cost", 0.0)
            c = CUM
        rec = {
            "model_short": ms, "model_id": mid, "split": "oneoff", "tier": "T0_baseline",
            "task_id": s.id, "entry_point": s.metadata["entry_point"],
            "ok": res.get("ok", False), "finish_reason": res.get("finish_reason", ""),
            "completion_tokens": res.get("completion_tokens", 0), "cost": res.get("cost", 0.0),
            "reasoning_len": len(res.get("reasoning", "")),
            "reasoning": res.get("reasoning", ""), "content": res.get("content", ""),
            "code": fixed_find_code(res.get("content", "")) if res.get("ok") else "",
            "error": res.get("error", ""),
        }
        with LOCK:
            with open(OUT_FILE, "a") as fh:
                fh.write(json.dumps(rec) + "\n")
        return rec, c

    n = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=24) as ex:
        for fut in concurrent.futures.as_completed([ex.submit(worker, j) for j in jobs]):
            out = fut.result()
            if not out:
                continue
            rec, c = out
            n += 1
            if n % 20 == 0 or not rec["ok"]:
                print(f"[{n:3d}/{len(jobs)}] {rec['model_short']:14s} {rec['task_id']:10s} fin={rec['finish_reason']:6s} reas={rec['reasoning_len']:4d} cum=${c:.3f}", flush=True)
    end_u = key_usage()
    print(f"DONE! Spend: ${end_u - start_u:.4f} (total key usage: ${end_u:.4f})", flush=True)


if __name__ == "__main__":
    main()
