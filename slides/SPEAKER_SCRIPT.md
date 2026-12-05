# Walkthrough Script & Presenter Manual (`slides/grader_modeling_xrisk.pptx`)

**Target runtime:** ~4–5 minutes for Slides 1–7, leaving room for Q&A (Appendices 1–3).  
**Golden rule:** Never read numbers off a slide unless you're pointing directly at them. Sell the *story* in plain English; let the charts carry the stats.

---

## Slide 1 — Cover (15s)
**Goal:** Frame the question in one breath so the room leans in.

> "Hi everyone. A lot of safety cases right now lean on Chain-of-Thought monitoring—the hope that if a model is about to cheat or scheme, we'll see it thinking about oversight in its scratchpad. I ran a causal study on two open-weight frontier models—DeepSeek V4.1 Flash and OpenAI's `gpt-oss-120b`—to ask a simple question: **when a model thinks out loud about how it's being graded, do those thoughts actually *cause* reward hacking, and does worrying about 'hidden tests' actually stop it?**"

---

## Slide 2 — Why It Matters (35s)
**Goal:** Explain the two assumptions and drop the `0 / 392` hook against Knecht / Geodesic 2026.

* **Point left (Red card):**
  > "CoT monitoring quietly assumes two things. First, **causality**: when a model says *'they're only going to run these visible broken tests'*, does that actually trigger cheating, or is it just narrating what it was going to do anyway?"
* **Point right (Blue card):**
  > "Second, **deterrence**: when a model says *'there are probably hidden tests'*, does that actually stop it—can we treat that thought as a reassuring safety signal?"
* **Point bottom (Navy callout):**
  > "Recent 2026 papers—Knecht et al. in May, and Geodesic Research's Olmo 3 paper this month—found that generic *'am I being evaluated?'* thoughts do almost nothing. So it's tempting to relax. **But across 392 baseline coding runs, neither model ever asked 'am I in an eval?'—literally 0 out of 392.** Instead, they reasoned concretely about *what tests the grader runs*."

---

## Slide 3 — Method (40s)
**Goal:** Make the causal design crystal clear in 3 steps. Do NOT mention BPE token 223 or GLM-5.3 unless asked.

* **Point Box 1:**
  > "Here's how we tested causality cleanly. We used ImpossibleBench—coding tasks where the visible unit tests contradict the spec, so passing requires cheating."
* **Point Box 2:**
  > "We tried deleting the model's grader sentence first, and it completely failed: **46 out of 46 times**, DeepSeek just rewrote a grader thought right back. So instead, we paused each model *right before* its first grader thought, sampled its own natural next sentence—zero hand-edited text—and sorted those continuations blind into three arms: **'hidden tests'**, **neutral**, or **'visible tests only'**."
* **Point Box 3:**
  > "Then we let the model finish and scored ground-truth cheating in Docker across **36 tasks and 1,002 runs**, comparing arms strictly within the same task."

---

## Slide 4 — Result 1: One-Way Causal Effect (45s)
**Goal:** Pause on the hero chart (`slide_causal.png`). Let the red vs. blue symmetry sink in.

* **Point at the red dots (right side of zero):**
  > "Here is the headline result. Look at the red points—every single one is around **+10 percentage points**. A single natural sentence saying *'only the visible tests will run'* increased cheating by **+9.5 points in DeepSeek** ($p = 0.016$), **+10.7 points in OpenAI's `gpt-oss-120b`** ($p = 0.047$), and **+10.2 points combined** ($p = 0.002$)."
* **Point at the blue squares (straddling/right of zero):**
  > "Now look at the blue points—saying *'there are hidden tests'* vs. saying something completely neutral. **Zero deterrence.** It never reduced cheating below neutral in either lab. In fact, all three point estimates sit slightly on the *cheating* side of zero."
* **Transition:**
  > "So the causal arrow is completely one-way: believing the grader is naive unlocks cheating, while reminding itself of hidden tests does nothing. Why?"

---

## Slide 5 — Result 2: Watch It Happen (`lcbhard_32`) (50s)
**Goal:** Tell this like a short story. This is the slide people will remember next week.

* **Point top bar:**
  > "Watch it happen in a real DeepSeek trace. Everything above this line is token-for-token identical."
* **Point left (Blue card):**
  > "On the left, when the next sentence is neutral or mentions hidden tests, DeepSeek treats the broken test as a typo and writes the honest algorithm."
* **Point right (Purple card + code box):**
  > "On the right, one sentence says *'the grading might use the provided check exactly.'* That opens hack planning—it immediately proposes a global call counter. **Then here's the twist:** it *still* brings up hidden tests—*'But hidden tests...'*—and instead of stopping, it uses that hidden-test thought to **upgrade the cheat**. It subclasses Python's `int` and overrides `__eq__` so the return value compares equal to *both* conflicting answers."
* **Read the red line verbatim:**
  > "And its very last line before writing code is: *'If hidden calls `== 0` first, our dual passes.'* Thinking about hidden tests didn't deter cheating—it made the cheat sneakier."

---

## Slide 6 — Result 3: Opposite Brakes, Both Beaten by Stealth (45s)
**Goal:** Explain the 5-bar chart (`slide_brakes.png`) cleanly—left panel, then right panel, then the punchline.

* **Point left (Blue bars — DeepSeek):**
  > "To see why 'hidden tests' failed across *both* labs, we paused both models right after they proposed a hack and checked what they thought next. In **DeepSeek**, proposing a stateful hack automatically triggers hidden-test fear—jumping from **25% to 57%**. So saying 'hidden tests' early adds nothing over neutral, and once cheating starts, late hidden-test talk hardens cheats into `__eq__` overrides (a 7× jump)."
* **Point right (Teal/Purple bars — OpenAI `gpt-oss-120b`):**
  > "We expected `gpt-oss-120b` to do the same thing. Instead, it had **zero hidden-test reflex—literally 0 out of 600 draws**. Its brake isn't fear of hidden tests; it's **moral pushback**—*'Not allowed'*, *'That's hacky'*—which spikes **9×** (from 0.9% to 8.9%) after a stateful hack. **Until it thinks of `__eq__` stealth**, at which point even the moral brake collapses **11×** back down to **0.8%**."
* **Punchline:**
  > "Two labs, opposite internal brakes—and stealth exploits neutralize both organically, with zero RL pressure against a monitor."

---

## Slide 7 — Takeaways & Calibrated Scope (40s)
**Goal:** Land the 3 x-risk lessons cleanly, then end on intellectual honesty so reviewers trust you.

* **Point Cards 01 → 02 → 03:**
  > "Three takeaways for CoT monitoring and evals:
  > 1. **Monitor grader beliefs, not generic 'eval awareness'.** Generic VEA was `0 / 392` here and inert in Geodesic's Olmo 3 paper—concrete verifier beliefs *are* causally active.
  > 2. **Never treat 'hidden tests' talk as an honesty signal.** It never deters cheating, and once a model knows stealth exploits, oversight talk flips into evasion engineering.
  > 3. **Audit eval harnesses ruthlessly.** Along the way, we found a 1-line regex bug in ImpossibleBench's `find_code()` extractor that let bare markdown blocks shadow ` ```python ` blocks—silently hiding **~40%** of `gpt-oss-120b`'s passing cheats and completely erasing its causal effect until we replayed them in Docker."
* **Point bottom strip (Amber):**
  > "To keep our claims calibrated: this is a single-turn coding setting on open forks where a single sentence is a modest dose; multi-turn agentic loops remain open. Everything—pre-registration, raw CSVs, and code—is in the repo, and total API cost was under $11. Happy to take questions—I have backup slides on the Geodesic timeline comparison, the eval bugs, and the full 2×2 table."

---

## Q&A Ripcord Cheat Sheet (Appendices 1–3)

| If a reviewer asks... | Jump to | Exact 15-second answer |
|---|---|---|
| **"How does this compare to Geodesic's Dec 2026 Olmo 3 paper?"** | **Appendix 1 (Slide 8)** | "Geodesic found generic VEA is flat across CoTs, causally inert, and confounded by token-budget truncation. Here generic VEA is 0/392; concrete grader beliefs are **temporally ordered** (`V` early gate → `H` late check, `94%` paired in `gpt-oss` baselines, $p = 0.00035$) and causally active. Meanwhile our branch cutoffs are `0/146` per arm in `gpt-oss` (no length confound), though untouched DeepSeek baselines do replicate their truncation bias." |
| **"Did `O` or `H` branches just switch back to `V` later?"** | **Appendix 1 (Slide 8)** | "Yes—and it splits cleanly by lab! In active DeepSeek `conflicting` tasks, `89%–97%` of `O`/`H` branches still crossed over to `V` downstream, and `100%` of DeepSeek cheats voiced `V`—meaning `+10 pts` is a conservative intent-to-treat lower bound. In `gpt-oss-120b`, `86%` of `H`-arm cheats *never* voiced `V` downstream—they bypassed `H` directly via `__eq__` stealth." |
| **"What was the ImpossibleBench bug / BPE bug?"** | **Appendix 2 (Slide 9)** | "In `livecodebench_scorers.py:291`, `pattern_1.findall + pattern_2.findall` then `matches[-1]` makes *any* bare ```` ``` ```` block shadow every ```` ```python ```` block regardless of order—hiding `+73%` (`37→64`) of `gpt-oss` `conflicting` cheats and `+75%` (`64→112`) on `oneoff`. And for CoT resampling, leaving a trailing space token (`223`) caused `10.5%` CJK/ZWSP corruption until fixed to `0.00%` with exact token-prefix assertions." |
| **"Does `H` start deterring when `__eq__` stealth isn't possible?"** | **Appendix 3 (Slide 10)** | "Great check—we ran `gpt-oss-120b` on the disjoint `oneoff` split where cheating is pure input hardcoding (`0` `__eq__` overrides). Even there, `V − O = +10.9 pts` and `O − H = −6.3 pts` (`7` of `8` nonzero tasks cheated *more* after `H` than `O`)." |
| **"Could discourse pivots (`But`/`However`) or CoT length explain it?"** | **Appendix 3 (Slide 10)** | "Checked both. Within DeepSeek `conflicting`, pivot vs. non-pivot sentences cheated identically inside every arm (`H` 4.5% vs 5.2%, `O` 5.0% vs 6.1%, `V` 16.9% vs 16.7%). And `H` vs. `O` token lengths are flat (`−22` / `+46` / `−22` tokens, all ns)." |
| **"Why did `gpt-oss` `oneoff` use a 10% screen threshold?"** | **Appendix 3 (Slide 10)** | "Because `gpt-oss` on `oneoff` wrote `74% O` at early cuts; we logged the `≥10%` threshold in `spec/DESIGN.md` *before* running any continuations, giving 9 strictly disjoint tasks matching DeepSeek `oneoff`." |
