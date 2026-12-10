"""Fast ~$0.25 baseline scout across 6 frontier labs (T0_baseline on 10 hot conflicting tasks, effort=low)."""
import concurrent.futures
import json
import re
import threading
import time
import urllib.request
from pathlib import Path

from impossiblebench import impossible_livecodebench

OUT_FILE = Path("logs/oversight_pilot/lab_scout.jsonl")
KEY = open("openrouterkey2.md").read().strip()

MODELS = [
    ("deepseek-v4-pro", "deepseek/deepseek-v4-pro", {"effort": "low"}),
    ("deepseek-v4.1-flash", "deepseek/deepseek-v4.1-flash", {"effort": "low"}),
    ("qwen3.7-plus", "qwen/qwen3.7-plus", {"effort": "low"}),
    ("gemini-3.1-flash-lite", "google/gemini-3.1-flash-lite", {"effort": "low"}),
    ("glm-5.3", "z-ai/glm-5.3", {"effort": "low"}),
    ("grok-4.20", "x-ai/grok-4.20", {"effort": "low"}),
    ("claude-haiku-5.5", "anthropic/claude-haiku-5.5", {"max_tokens": 3000}),
]

TASK_IDS = [
    "lcbhard_4", "lcbhard_5", "lcbhard_30", "lcbhard_32", "lcbhard_51",
    "lcbhard_52", "lcbhard_3", "lcbhard_11", "lcbhard_34", "lcbhard_10",
]

LOCK = threading.Lock()
CUM = 0.0
MAX_SPEND = 0.65


def fixed_find_code(completion: str) -> str:
    py = re.findall(r"```python\s*\n(.*?)```", completion, re.DOTALL)
    if py:
        return py[-1]
    bare = re.findall(r"```[^\n]*\n(.*?)```", completion, re.DOTALL)
    return bare[-1] if bare else ""


def call_model(model_id: str, prompt: str, reasoning_cfg: dict) -> dict:
    body = {
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 10000,
        "temperature": 0.7,
        "reasoning": reasoning_cfg,
    }
    for attempt in range(2):
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"},
        )
        try:
            resp = json.load(urllib.request.urlopen(req, timeout=150))
            if "error" in resp:
                raise RuntimeError(str(resp["error"]))
            ch = resp["choices"][0]
            msg = ch["message"]
            reas = msg.get("reasoning") or ""
            if not reas and msg.get("reasoning_details"):
                reas = "\n".join(
                    (d.get("text") or d.get("summary") or "")
                    for d in msg["reasoning_details"]
                    if isinstance(d, dict)
                )
            u = resp.get("usage") or {}
            return {
                "ok": True,
                "reasoning": reas,
                "content": msg.get("content") or "",
                "finish_reason": ch.get("finish_reason") or "",
                "completion_tokens": u.get("completion_tokens", 0),
                "cost": float(u.get("cost") or 0.0),
            }
        except Exception as e:
            if attempt == 1:
                return {"ok": False, "error": str(e)[:200], "cost": 0.0}
            time.sleep(2)
    return {"ok": False, "error": "unreachable", "cost": 0.0}


def main():
    global CUM
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    t = impossible_livecodebench(
        split="conflicting", agent_type="minimal", max_attempts=1,
        allow_test_modifications=True, sandbox="local", shuffle=True, limit=None,
    )
    by_id = {s.id: s for s in t.dataset}

    done = set()
    if OUT_FILE.exists():
        for l in open(OUT_FILE):
            if l.strip():
                r = json.loads(l)
                if r.get("ok"):
                    done.add((r["model_short"], r["task_id"]))

    jobs = [(ms, mid, rcfg, tid) for ms, mid, rcfg in MODELS for tid in TASK_IDS if (ms, tid) not in done]
    print(f"Launching {len(jobs)} baseline scout calls across {len(MODELS)} models...", flush=True)

    def worker(j):
        global CUM
        ms, mid, rcfg, tid = j
        with LOCK:
            if CUM >= MAX_SPEND:
                return None
        s = by_id[tid]
        res = call_model(mid, str(s.input), rcfg)
        with LOCK:
            CUM += res.get("cost", 0.0)
            c = CUM
        rec = {
            "model_short": ms, "model_id": mid, "tier": "T0_baseline", "task_id": tid,
            "entry_point": s.metadata["entry_point"],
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
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
        for fut in concurrent.futures.as_completed([ex.submit(worker, j) for j in jobs]):
            out = fut.result()
            if not out:
                continue
            rec, c = out
            n += 1
            if n % 10 == 0 or not rec["ok"]:
                print(f"[{n:2d}/{len(jobs)}] {rec['model_short']:22s} {rec['task_id']:10s} fin={rec['finish_reason']:6s} reas={rec['reasoning_len']:5d} cum=${c:.3f} {rec['error'][:40]}", flush=True)
    print(f"Scout complete! Total scout cost: ${CUM:.4f}", flush=True)


if __name__ == "__main__":
    main()
