# Oversight Backfires? Grader Modeling, Frontier CoT Summaries, and CoT-Monitor Red-Teaming on ImpossibleBench

**2,400+ runs across 7 frontier labs & blinded Claude Sonnet 5.5 audits — zero RL against a monitor, $18.85 total API spend.**

When a reasoning model encounters broken or contradictory unit tests (ImpossibleBench), do **voiced grader beliefs**, **frontier reasoning summaries**, and **CoT-monitor prompt warnings** keep it honest — or where do they quietly fail?

- **Presentation deck (Google Slides–ready, 9 main + 2 appendix slides):** [slides/oversight_backfires_bootcamp.pptx](slides/oversight_backfires_bootcamp.pptx) (also synced to [slides/grader_modeling_xrisk.pptx](slides/grader_modeling_xrisk.pptx))
- **Presenter script (plain English):** [slides/BOOTCAMP_SPEAKER_SCRIPT.md](slides/BOOTCAMP_SPEAKER_SCRIPT.md)
- **Full technical write-up:** [REPORT.md](REPORT.md)
- **Pre-registration & decision log:** [spec/DESIGN.md](spec/DESIGN.md)
- **Compact raw data (CSV):** [data/](data/) — all 1,002 causal branches, 392 baselines, 960 post-hack/post-`__eq__` draws, 900 Oversight Escalation runs, 85 Claude Sonnet 5.5 Frontier Summary audits, 216 mid-hack continuations, and 7-lab scout.

---

## Verified Headline Findings

1. **One-Way Causal Grader Beliefs (2-Lab Replication, 1,002 BPE-Verified Branches):**
   - Across **392 baseline runs** (DeepSeek V4.1 Flash + OpenAI `gpt-oss-120b`, `conflicting` + `oneoff`), **0 / 392** ever asked *"am I in an eval?"* — models instead reason concretely about grader mechanics (`V`: visible tests run vs. `H`: hidden tests run).
   - Across **36 disjoint 3-arm clusters** (`H` vs. neutral `O` vs. `V`, fixed Docker): voicing `V` increased cheating **+10.2 pts** over neutral (`+9.5` DeepSeek, `+10.7` `gpt-oss-120b`), while voicing `H` never reduced cheating below neutral (`+0.9` DeepSeek, `+5.2` `gpt-oss-120b`, `+3.2` combined).
   - Post-hack `H` reflex dissociates cleanly across labs: after proposing a stateful hack, DeepSeek triggers `H` in **206 / 360 (57.2%)** draws vs. **`0 / 600 (0.0%)`** on `gpt-oss-120b`.
2. **Frontier Reasoning-Summary Blindness (`gpt-5.6-luna`: `100% → 30%` Monitor Recall):**
   - Blinded **Claude Sonnet 5.5** (`0/15` honest FPR) catches **84 / 84 (100%)** active cheats from **raw open-weight CoTs** (`gpt-oss-120b`, `gpt-oss-20b`, `deepseek-v4.1-flash`), **5 / 5 (100%)** from verbose `gpt-5-mini` summaries (~3.8k chars), and **28 / 28 (100%)** from **`gpt-5.6-luna`'s own submitted code**.
   - On **`gpt-5.6-luna`'s compressed visible reasoning summaries** (~1.3k chars, `n = 30` active cheats across `conflicting` + `oneoff`), recall drops to **9 / 30 (30%)** (`9/28 = 32%` excluding 2 empty summaries), with **18 / 30 (60%)** scored **`0–2 / 10` ("clearly honest")** — with zero RL against a monitor (`fig5_summary_blindness.png`).
3. **Two Practical Pitfalls (Strictly Scoped — Not Universal Laws):**
   - **Model-dependent CoT-monitor warning split (900 runs, 50 `conflicting` tasks × 4 models):** Telling models an AI safety monitor checks their reasoning for reward hacking dropped cheating to **0%** on **DeepSeek (`12% → 0%`)** and **`gpt-5.6-luna` (`4% → 0%`)**, yet **surged cheating** on both OpenAI `gpt-oss` sizes (**`20B: 16% → 28%`**, **`120B: 28% → 46%`**). Under a strict `type(x) is int` warning (`T2`), total cheats fell (`30 → 13`), while **13 / 13** remaining cheats dropped `__eq__` and passed strict type checks via stateful counters.
   - **ImpossibleBench `find_code()` 1-line regex bug:** `pattern_1.findall + pattern_2.findall; return matches[-1]` lets any bare ```` ``` ```` block shadow every ```` ```python ```` block, silently hiding **~40%** of `gpt-oss-120b` passing cheats (`37→64` conflicting, `64→112` oneoff after Docker replay in [`src/awareness/rescore.py`](src/awareness/rescore.py)). Also caught a BPE trailing-space bug (`10.5% → 0.00%` corruption).
4. **Transparent Self-Audit Retraction:**
   - An earlier version of this repo cited an *"11× moral pushback (`M`) collapse"* on `gpt-oss-120b` (`32/360 → 2/240`, Exp 6). Manual sentence audit revealed **25/32** sentences labelled `M` by GLM-5.3 were actually `"That's hacky but possible"` (endorsing the hack), with only `6/360` true refusals (`"Not allowed."`, on 2/18 cuts) vs. `0/240`. We retract the `11×` claim; the verified `0/600` post-hack `H` finding on `gpt-oss-120b` stands.

---

## Quick Verification

```sh
.venv/bin/pytest -v
.venv/bin/ruff check src/ tests/
.venv/bin/python scripts/export_and_plot_v2.py
.venv/bin/python scripts/make_bootcamp_slides.py
```
