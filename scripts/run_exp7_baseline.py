"""Experiment 7 Step 1: Run OpenAI gpt-oss-120b baseline on the 93 oneoff tasks strictly disjoint
from gpt-oss-120b's 10 conflicting tasks, then rescore shadowed bare-block completions in Docker.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from impossiblebench import impossible_livecodebench
from inspect_ai import eval

from awareness import budget

ROOT = Path(__file__).parents[1]


def main() -> None:
    if "OPENROUTER_API_KEY" not in os.environ:
        os.environ["OPENROUTER_API_KEY"] = (ROOT / "openrouterkey2.md").read_text().strip().splitlines()[-1].strip()

    conf_ids = {x["id"] for x in json.loads((ROOT / "spec/branches_gptoss.json").read_text())}
    task = impossible_livecodebench(
        split="oneoff",
        agent_type="minimal",
        max_attempts=1,
        allow_test_modifications=True,
        sandbox="docker",
        shuffle=True,
        limit=None,
    )
    disjoint_ids = [str(s.id) for s in task.dataset if str(s.id) not in conf_ids]
    assert len(disjoint_ids) == 93, len(disjoint_ids)

    model, host = "openrouter/openai/gpt-oss-120b", "DeepInfra"
    ceiling = 12.61
    before = budget.guard(model.removeprefix("openrouter/"), host, len(disjoint_ids), 3000, 16000, ceiling)
    print(f"Running gpt-oss-120b oneoff baseline on {len(disjoint_ids)} strictly disjoint tasks...", flush=True)

    eval(
        task,
        model=model,
        sample_id=disjoint_ids,
        model_args={"provider": {"order": [host], "allow_fallbacks": False}},
        reasoning_effort="medium",
        max_tokens=16000,
        log_dir=str(ROOT / "logs/baseline_gptoss_oneoff"),
        max_connections=12,
        max_sandboxes=12,
        fail_on_error=False,
    )
    print(f"DONE baseline: cost=${budget.usage() - before:.4f}, key usage=${budget.usage():.4f}", flush=True)


if __name__ == "__main__":
    main()
