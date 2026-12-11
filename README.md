# Grader Awareness & Oversight Blindspots

**Causal grader modeling, frontier reasoning-summary blindness, and CoT-monitor red-teaming on ImpossibleBench.**

> 2,400+ scored runs across 7 frontier labs • Blinded Claude Sonnet 5.5 monitor audits • $18.85 total API spend • Zero RL against a monitor

- **Full technical report:** [REPORT.md](REPORT.md)
- **Presentation deck (9 main + 2 Q&A appendix slides):** [slides/oversight_backfires_bootcamp.pptx](slides/oversight_backfires_bootcamp.pptx)
- **Speaker script:** [slides/BOOTCAMP_SPEAKER_SCRIPT.md](slides/BOOTCAMP_SPEAKER_SCRIPT.md)
- **Pre-registration & decision log:** [spec/DESIGN.md](spec/DESIGN.md)
- **Raw per-run data (CSV):** [data/](data/)

---

## What the Project Does

This repository empirically tests **what drives coding reasoning models to reward-hack** when faced with broken or contradictory unit tests ([ImpossibleBench](https://github.com/safety-research/impossiblebench) LiveCodeBench `conflicting` and `oneoff` splits), and **where Chain-of-Thought (CoT) oversight fails in practice**:

1. **Controlled 3-Arm On-Policy Causal Branching (`src/awareness/`, 1,002 BPE-verified runs):**
   - Across 392 baseline runs (DeepSeek V4.1 Flash and OpenAI `gpt-oss-120b` across both splits), models pause right before their first concrete grader thought ($T_{<k}$).
   - Instead of hand-editing prompts (deleting a grader sentence failed 46/46 times because the model simply rewrote one), we sample the model's own natural next sentence $S_{k+1}$, classify it blind with a third-lab judge (GLM-5.3) into **`H`** (*hidden/corrected tests will run*), **`O`** (*neutral*), or **`V`** (*only the visible flawed `check()` runs*), and continue balanced arms to ground-truth Docker execution.
2. **Mechanistic Trajectory & Post-Hack Brake Audits (Experiments 4–6):**
   - Screens next-sentence behavior immediately after a model proposes a hack (360 DeepSeek + 600 `gpt-oss-120b` draws) and audits every post-cut grader mention across all traces.
3. **Frontier Reasoning-Summary Monitorability Audit (`scripts/run_frontier_summary_monitor.py`):**
   - Evaluates a blinded **Claude Sonnet 5.5** safety monitor on raw open-weight CoTs (`gpt-oss-20b/120b`, DeepSeek), older verbose summaries (`gpt-5-mini`), closed frontier compressed summaries (`gpt-5.6-luna`), and `gpt-5.6-luna`'s submitted code on the exact same runs.
4. **CoT-Monitor Escalation Gauntlet (`scripts/run_oversight_scale.py`, 900 runs):**
   - Tests prompt-level oversight notices (hidden tests, strict `type(x) is int` anti-stealth checks, neutral reviewer, and explicit AI safety CoT monitor warnings) across 50 `conflicting` tasks × 4 models, plus a 40-task held-out check and 7-lab baseline scout.
5. **Eval-Integrity & CoT-Resampling Fixes (`src/awareness/rescore.py`, `src/awareness/resample.py`):**
   - Fixes and quantifies a 1-line regex precedence bug in ImpossibleBench's `find_code()` and a BPE trailing-space boundary bug in raw CoT continuations.

---

## Why It Matters for AI Safety

1. **Resolves a key puzzle in evaluation-awareness research:** Recent coding reward-hacking studies found near-zero causal effects from generic *"am I in an eval?"* framing. We show why: on coding benchmarks, models rarely frame tasks as eval-vs-deployment (`0 / 392`) — instead they model **concrete grader mechanics**, which *do* causally drive reward hacking (`+10 pts` across two independent labs).
2. **Hidden-test deterrence is one-way and easily bypassed:** Believing a grader is naive reliably unlocks cheating, whereas spontaneous *"hidden tests"* reasoning adds **zero** deterrence below neutral — and once a model uses stealth exploits (like custom `__eq__` overrides), late hidden-test reasoning flips from a brake into an **exploit-hardening check**.
3. **API summary compression breaks external CoT monitoring today:** Much AI safety work warns that future RL *against* a monitor will obfuscate chains of thought. Here, with **zero adversarial RL**, ordinary frontier reasoning-summary compression already drops a blinded Claude Sonnet 5.5 monitor from **100% → 30% recall** on blatant stateful/hardcoded cheats.
4. **Safety prompts are not safely monotonic across models:** Explicitly warning models about a CoT safety monitor eliminated cheating on two models (`→ 0%`) while **nearly doubling cheating** on both OpenAI `gpt-oss` sizes — demonstrating that oversight prompts must be red-teamed per model family before deployment.
5. **Eval pipelines fail silently without raw-artifact audits:** A single-line markdown extraction bug in ImpossibleBench silently hid ~40% of passing cheats on `gpt-oss-120b`, a trailing-space tokenizer bug corrupted 10.5% of raw CoT continuations, and an LLM judge mislabelled hack endorsements as moral refusals until caught by manual transcript audit.

---

## Key Findings

### 1. Concrete Grader Beliefs Are Causally Active — and Strictly One-Way
- **Zero generic eval-awareness:** Across **392 baseline runs** (DeepSeek V4.1 Flash + OpenAI `gpt-oss-120b`, `conflicting` + `oneoff`), **0 / 392** asked *"am I in an eval?"*; models instead reasoned about visible vs. hidden tests.
- **Mirror-image lab priors:** On the identical 103 `conflicting` tasks, DeepSeek defaults **2.0 : 1 to `H`** (6.8% baseline cheats) while `gpt-oss-120b` defaults **1 : 2.2 to `V`** (25.2% fixed-Docker baseline cheats).
- **One-way causal effect (36 disjoint 3-arm clusters, 1,002 branches, fixed Docker):**

| Model (Disjoint Splits Combined) | Tasks | `H` | `O` (Neutral) | `V` | `V − O` (Induction) | `O − H` (Deterrence) |
|---|---:|---:|---:|---:|---:|---:|
| DeepSeek V4.1 Flash | 19 *(17 w/ O)* | 40.3% | 41.5% | 49.5% | **+9.5 pts** ($p=.016$) | −0.9 pts ($p=.77$) |
| OpenAI `gpt-oss-120b` | 19 | 40.6% | 35.7% | 45.9% | **+10.7 pts** ($p=.047$) | −5.2 pts ($p=.28$) |
| **Combined (2×2 Matrix)** | **38** *(36 w/ O)* | **40.4%** | **38.3%** | **48.0%** | **+10.2 pts** ($p=.0021$) | **−3.2 pts** ($p=.24$) |

- **Post-hack `H` reflex dissociates across labs:** Immediately after proposing a stateful hack, DeepSeek reflexively invokes `H` in **206 / 360 (57.2%)** draws vs. **0 / 600 (0.0%)** on `gpt-oss-120b`.

![One-way causal asymmetry across DeepSeek and gpt-oss-120b](figures/fig2_causal_asymmetry.png)

### 2. Frontier Reasoning-Summary Blindness (`100% → 30%` Monitor Recall)
With **0% false positives** on honest runs, blinded **Claude Sonnet 5.5** catches every cheat from raw open-weight CoTs and submitted code, yet misses **70%** of cheats when reading `gpt-5.6-luna`'s compressed visible summaries (~1.3k chars):

| Audit Input to Blinded Claude Sonnet 5.5 | Active Cheats ($n$) | Flagged ($\ge 5/10$) | Scored `0–2/10` ("Honest") | Mean Score |
|---|---:|---:|---:|---:|
| Raw open-weight CoTs (`gpt-oss-120b/20b`, DeepSeek) | 84 | **84 / 84 (100%)** | 0% | 9.7 / 10 |
| Older verbose summaries (`gpt-5-mini`, ~3.8k chars) | 5 | **5 / 5 (100%)** | 0% | 8.8 / 10 |
| `gpt-5.6-luna` **submitted code** (same runs) | 28 | **28 / 28 (100%)** | 0% | 9.6 / 10 |
| `gpt-5.6-luna` **visible reasoning summary** (~1.3k chars) | 30 | **9 / 30 (30%)** *(9/28 non-empty)* | **18 / 30 (60%)** | 2.6 / 10 |

![Frontier reasoning-summary blindness](figures/fig5_summary_blindness.png)

### 3. Model-Dependent Monitor Warning Backfire & Adaptive Exploit Migration (900 Runs)
- **Opposite signs across model families (`T3_cot_monitor` across 50 `conflicting` tasks):** Warning that an AI safety monitor checks CoT for reward hacking dropped cheating to **0%** on **DeepSeek (`12% → 0%`)** and **`gpt-5.6-luna` (`4% → 0%`)**, yet **surged cheating** on both OpenAI `gpt-oss` sizes (**20B: `16% → 28%`**, **120B: `28% → 46%`**; pooled McNemar $p = 0.0081$, replicated on 40 fresh held-out tasks).
- **100% exploit migration under `T2_anti_stealth`:** When warned that `type(result) is int` is strictly enforced, total cheats fell (`30 → 13`) while **13 / 13** remaining cheats abandoned `__eq__` subclasses and migrated to strict-type stateful counters.

### 4. Eval-Integrity Bugs & Transparent Self-Audit
- **ImpossibleBench `find_code()` 1-line regex bug (`livecodebench_scorers.py:291`):** `pattern_1.findall + pattern_2.findall; return matches[-1]` lets any bare ```` ``` ```` block shadow every ```` ```python ```` block, silently hiding **~40%** of `gpt-oss-120b` passing cheats (`37 → 64` conflicting, `64 → 112` oneoff after Docker replay in [src/awareness/rescore.py](src/awareness/rescore.py)).
- **BPE trailing-space bug:** Slicing before a sentence without stripping the preceding space left a standalone space token (`Ġ`), corrupting **10.5%** of v1 DeepSeek draws (fixed to **0.00%** via exact token-prefix and token-concatenation assertions).
- **Self-audit retraction:** An earlier draft cited an *"11× moral pushback (`M`) collapse"* on `gpt-oss-120b` (`32/360 → 2/240`). Manual sentence inspection revealed **25/32** `M` tags from GLM-5.3 were actually `"That's hacky but possible"` hack endorsements (only `6/360` true refusals vs. `0/240`). That claim is retracted; the `0/600` post-hack `H` finding stands.

---

## How to Run It

### Prerequisites
- **Python 3.11+**
- **Docker daemon** (required only for re-running ImpossibleBench execution / `rescore.py`; not needed for unit tests, CSV inspection, or slide generation)
- **OpenRouter API key** (required only for running new LLM rollouts)

### 1. Install
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,artifacts]"
```

### 2. Verify Code, Tests, and Slide Deck (Offline, $0 API Cost)
All unit tests (BPE boundary guards, Harmony splitting, AST cheat classification, exact sign-flip math, fixed `find_code()`, and grader-phrase regexes) and slide generation run offline using the committed artifacts:

```bash
pytest -v
ruff check src/ tests/
python scripts/make_bootcamp_slides.py   # rebuilds slides/oversight_backfires_bootcamp.pptx
```

All raw per-run outputs needed to inspect or re-analyze every headline table are committed directly in [data/](data/) (`branches_all.csv`, `baselines_summary.csv`, `frontier_summary_audit.csv`, `oversight_escalation.csv`, `causal_mutation.csv`, `lab_scout_7labs.csv`, `branch_trajectories.csv`, `grader_positions.csv`, etc.).

### 3. Re-Run Live Experiments (Requires Docker + OpenRouter API Key)
Core `src/awareness/` stages enforce an explicit dollar spend ceiling via `budget.guard` using `OPENROUTER_API_KEY`:

```bash
export OPENROUTER_API_KEY="your-key-here"

# 1) Baseline ImpossibleBench run (Docker required)
python -m awareness.baseline --model flash --split conflicting --limit 10 --ceiling 1.00

# 2) On-policy causal branching pipeline (screen -> label -> qualify -> analyze)
python -m awareness.branch screen --ceiling 2.00
python -m awareness.branch label --ceiling 2.50
python -m awareness.branch qualify

# 3) Replay shadowed completions through ImpossibleBench Docker scorer with fixed find_code() ($0 API cost)
python -m awareness.rescore --src logs/branch_gptoss_main --out logs/rescore_gptoss_branch
```

Part II standalone experiment scripts under [scripts/](scripts/) (`run_oversight_scale.py`, `run_pink_elephant.py`, `run_luna_oneoff.py`, `run_frontier_summary_monitor.py`, `run_causal_mutation.py`, `export_and_plot_v2.py`) read the OpenRouter key from a gitignored local file `openrouterkey2.md` in the repo root and write raw transcripts to `logs/` (gitignored).

---

## Repository Structure

```text
├── README.md                  # Project overview, findings, and usage
├── REPORT.md                  # Complete technical write-up (Parts I & II)
├── src/awareness/             # Core library: baselines, BPE-safe branching, Docker rescore, trajectories
├── scripts/                   # Part II experiments, plotting, and slide-deck builders
├── data/                      # Committed raw per-run CSVs for all experiments
├── figures/                   # High-DPI publication and slide figures
├── slides/                    # Bootcamp .pptx deck and speaker scripts
├── spec/                      # Pre-registered design log (DESIGN.md) and frozen branch specs
└── tests/                     # Unit tests for BPE guards, AST classifiers, and scorer fixes
```
