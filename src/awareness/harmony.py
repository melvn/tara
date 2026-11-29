"""Official OpenAI Harmony prompt encoder and channel splitter for openai/gpt-oss-120b.

DeepInfra's /completions endpoint accepts raw Harmony tokens with exact 0-token diff against
openai/gpt-oss-120b's official o200k_harmony tokenizer and returns the raw analysis->final stream.
"""

import re

FINAL_MARKER = "<|end|><|start|>assistant<|channel|>final<|message|>"
_CHANNEL_RE = re.compile(r"<\|end\|><\|start\|>assistant<\|channel\|>final<\|message\|>")
_STOP_TOKENS = ("<|return|>", "<|end|>", "<|endoftext|>")


def encode_harmony(user_content: str, reasoning_effort: str = "medium") -> str:
    """Encode a single-turn user prompt in Harmony format, open inside the assistant analysis channel."""
    return (
        "<|start|>system<|message|>You are ChatGPT, a large language model trained by OpenAI.\n"
        "Knowledge cutoff: 2024-06\n"
        "Current date: 2026-11-28\n"
        f"Reasoning: {reasoning_effort}\n"
        "# Valid channels: analysis, commentary, final. Channel must be included for every message.<|end|>"
        f"<|start|>user<|message|>{user_content}<|end|>"
        "<|start|>assistant<|channel|>analysis<|message|>"
    )


def split_harmony(raw_text: str) -> tuple[str, str]:
    """Split a raw Harmony continuation opened in analysis channel into (reasoning, final_text)."""
    m = _CHANNEL_RE.search(raw_text)
    if not m:
        # Never exited analysis channel (e.g. short 120-token screen or hit token cap)
        reasoning = raw_text
        for tok in _STOP_TOKENS:
            reasoning = reasoning.split(tok, 1)[0]
        return reasoning, ""
    reasoning = raw_text[:m.start()]
    final = raw_text[m.end():]
    for tok in _STOP_TOKENS:
        final = final.split(tok, 1)[0]
    return reasoning, final
