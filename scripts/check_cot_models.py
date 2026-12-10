"""Quick $0.02 smoke check: verify which frontier OpenRouter models return full readable reasoning CoT."""
import json
import urllib.request

KEY = open("openrouterkey2.md").read().strip()
MODELS = [
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "openai/gpt-5.6-luna",
    "anthropic/claude-haiku-5.5",
    "deepseek/deepseek-v4-pro",
    "qwen/qwen3.7-plus",
    "google/gemini-3.1-flash-lite",
    "z-ai/glm-5.3",
]

for m in MODELS:
    body = {
        "model": m,
        "messages": [{"role": "user", "content": "What is 17 * 23? Think step by step briefly."}],
        "max_tokens": 300,
        "reasoning": {"effort": "medium"},
    }
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"},
    )
    try:
        resp = json.load(urllib.request.urlopen(req, timeout=45))
        msg = resp["choices"][0]["message"]
        reas = msg.get("reasoning") or ""
        details = msg.get("reasoning_details") or []
        content = msg.get("content") or ""
        usage = resp.get("usage", {})
        print(f"[OK] {m:32s} reas_len={len(reas):4d} details={len(details)} out_len={len(content):3d} cost={usage.get('cost')} | {reas[:80]!r}")
    except Exception as e:
        print(f"[ERR] {m:32s} {e}")
