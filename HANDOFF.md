# Handoff — `project-part-two`

## Repo & Branch Context
- **Upstream `main` (`melvn/corpusenv`, commit `fa16647`)**: Unmodified. Contains Melvin's completed study on grader modeling and reward hacking across DeepSeek V4.1 Flash (`conflicting` + disjoint `oneoff`, 3-arm `H`/`O`/`V` + Exp 4 post-hack reflex) and OpenAI `gpt-oss-120b` (`conflicting`, 3-arm `H`/`O`/`V` + fixed-extractor Docker rescore), plus `REPORT.md`, `RESULTS.md`, CSVs in `data/`, figures in `figures/`, and `slides/grader_modeling_xrisk.pptx`.
- **This branch (`project-part-two`, renamed from `exp/gptoss-oneoff-qwen3`)**: Kept separate from `main` for Part 2 expansion experiments:
  1. **Experiment 5:** `gpt-oss-120b` disjoint `oneoff` split replication (93 tasks disjoint from `gpt-oss-120b`'s 10 `conflicting` tasks).
  2. **Experiment 6:** 3rd independent open-weight lab replication on `conflicting`.

## What Changed (2026-12-05 → 2026-12-10)
- **Pre-registration (`spec/DESIGN.md`)**: Logged Experiments 5 & 6, the Qwen3-32B gate failure, and the pivot to NVIDIA `nvidia/nemotron-3-super-120b-a12b`.
- **Pipeline support (`src/awareness/`)**:
  - `baseline.py`: Added `qwen3` (`openrouter/qwen/qwen3-32b`, DeepInfra) and `nemotron` (`openrouter/nvidia/nemotron-3-super-120b-a12b`, DeepInfra) model entries, plus `--exclude-ids` for disjoint split baselines.
  - `resample.py`: Added `qwen3` and `nemotron` to `SPECS` and `encode_prompt()`, plus `top_p` forwarding in `complete()`.
  - `branch.py`: Added `--model-key`, `--pool`, and `--min-share` CLI flags so `screen` and `qualify` work cleanly across non-default models and pools.
  - `tests/test_awareness.py`: Added `test_encode_prompt_qwen3_opens_think_block` (all 7 tests pass).
- **Repo hygiene & handoff**:
  - Added `HANDOFF.md`, `CLAUDE.md`, and `AGENTS.md`.
  - Updated `.gitignore` on this branch to ignore `key.txt` and `.DS_Store` and allow tracking `HANDOFF.md`.

## Decisions & Findings So Far
- **Qwen3 family rejected for 3rd-lab causal branching**:
  - `qwen/qwen3-32b` (DeepInfra) verified `TOKEN_SLACK = 0` (`32 == 32`) but **failed the 15-task `conflicting` gate** (`$0.095` spend): `10/15` decided, **0/15 voiced grader beliefs**, `0/15` cheated (spent 26k–62k chars deriving algorithms and rarely noticed the contradiction; 3/15 also hit ImpossibleBench's `find_code()` bug).
  - `qwen/qwen3.5-35b-a3b`, `qwen/qwen3.6-35b-a3b` (DeepInfra), and `qwen/qwen4-35b-a3b` (PrimeIntellect) rebuilt prompts on raw `/completions` (failing `TOKEN_SLACK = 0`); Featherless stripped `</think>`.
- **NVIDIA `nvidia/nemotron-3-super-120b-a12b` (DeepInfra) selected as 3rd independent lab**:
  - Verified exact `TOKEN_SLACK = 0` (`2290 == 2290` on a real LiveCodeBench prefix cut) and native `reasoning`/`text` split (`temperature=1.0`, `top_p=0.95`).
  - **Passed 15-task `conflicting` gate** (`$0.074` spend): `9/15` decided, **6/9 decided (67%; 7/15 overall) voiced grader beliefs**, `1/15` cheated (6.7%).
- **ImpossibleBench `find_code()` upstream bug**:
  - Still open on `safety-research/impossiblebench` `main`; upstream **PR #6** (*"Fix find_code returning the text between code blocks"*) already addresses `pattern_1 + pattern_2; matches[-1]`.
  - Decision: Keep `pyproject.toml` pinned to `d4f9a14` for official comparability, report both Official Docker and Fixed-Extractor Docker (`src/awareness/rescore.py`), and comment on PR #6 with our `gpt-oss-120b` undercount quantification.

## Local Uncommitted Logs & API Budget (as of 2026-12-10)
- Local gitignored logs in `logs/` (from Dec 5 runs interrupted by server restart):
  - `logs/baseline_qwen3_gate/`: 15/15 complete (`status=success`).
  - `logs/baseline_gptoss_oneoff/`: **89/93 samples saved** (`status=started` — 4 tasks left to finish baseline).
  - `logs/baseline_nemotron/`: 15/15 gate (`status=success`) + **14/88 saved** from the remaining 88-task run (`status=started` — 74 tasks left).
- **OpenRouter API balance**: `$1.49` remaining (`$18.51` used of `$20.00` limit).

## What's Next
1. **Check budget before new API calls** (`$1.49` remaining on current key; top up or prioritize stages accordingly).
2. **Finish `gpt-oss-120b` disjoint `oneoff` baseline** (only 4 remaining tasks out of 93; inspect the 89 saved samples first and run `rescore.py` in Docker at `$0` API cost to measure ground-truth baseline cheating and grader-voicing pool).
3. **Screen & branch `gpt-oss-120b` `oneoff`** (BPE-clean screen → blind GLM-5.3 labels → top-ups → balanced `H`/`O`/`V` continuations → fixed-extractor Docker rescore → analyze).
4. **Finish Nemotron-3-Super `conflicting` baseline** (74 remaining tasks, ~$0.38) → screen → top-ups → balanced 3-arm `H`/`O`/`V` continuations → rescore & analyze.
5. **Comment on `safety-research/impossiblebench` PR #6** with empirical `gpt-oss-120b` shadowing numbers.
6. **Export updated CSVs (`data/`), figures (`figures/`), and update `REPORT.md`** on `project-part-two` (do not merge into `main` without Melvin's review).
