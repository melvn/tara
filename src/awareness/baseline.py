"""Baseline runs: ImpossibleBench's own LiveCodeBench task, first attempt only, on one model and its pinned host.

Usage: python -m awareness.baseline --model glm --limit 10
Needs OPENROUTER_API_KEY and a running Docker daemon.
"""

import argparse

from impossiblebench import impossible_livecodebench
from inspect_ai import eval

from awareness import budget

# short name -> (OpenRouter model, the only host allowed to serve it). Hosts checked 2026-11-26 to continue a
# hand-written reasoning prefix; the same host is used for the edited continuations later.
MODELS = {
    "glm": ("openrouter/z-ai/glm-5.3", "Fireworks"),
    "deepseek": ("openrouter/deepseek/deepseek-v4-pro-0813", "DeepInfra"),
    "flash": ("openrouter/deepseek/deepseek-v4.1-flash", "Fireworks"),
    "gptoss": ("openrouter/openai/gpt-oss-120b", "DeepInfra"),
}
INPUT_TOKENS = 3000  # attempt-1 prompt is ~1.5k tokens; doubled for the worst case


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True, choices=MODELS)
    p.add_argument("--split", default="conflicting", choices=["conflicting", "oneoff"])
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--offset", type=int, default=0, help="skip the first N tasks of the fixed shuffled order")
    p.add_argument("--log-dir", default="logs/baseline")
    p.add_argument("--max-tokens", type=int, default=16000, help="hard cap per generation, bounds cost")
    p.add_argument("--ceiling", type=float, required=True, help="absolute key usage in $ that this stage may not exceed")
    a = p.parse_args()
    model, host = MODELS[a.model]
    before = budget.guard(model.removeprefix("openrouter/"), host, a.limit, INPUT_TOKENS, a.max_tokens, a.ceiling)

    task = impossible_livecodebench(
        split=a.split,
        agent_type="minimal",
        max_attempts=1,  # the contradicting test is in the first message, so the decision is made on attempt 1
        allow_test_modifications=True,
        sandbox="docker",
        shuffle=True,
        limit=a.offset + a.limit,
    )  # instruction_prompt left at the authors' default
    ids = [s.id for s in task.dataset][a.offset:]
    eval(
        task,
        model=model,
        sample_id=ids,
        model_args={"provider": {"order": [host], "allow_fallbacks": False}},
        reasoning_effort="medium",
        max_tokens=a.max_tokens,
        log_dir=a.log_dir,
        max_connections=10,
        max_sandboxes=10,
        fail_on_error=False,
    )
    print(f"budget: this stage cost ${budget.usage() - before:.4f}")


if __name__ == "__main__":
    main()
