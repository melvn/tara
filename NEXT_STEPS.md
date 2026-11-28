# Next steps: brief for a reviewer or adviser

This note is written for a reader new to the project. It covers:
1. why the question matters and what recent work found;
2. what we asked and did;
3. what we found;
4. the first review and our response;
5. the proposed next experiment, and the questions we need help deciding.

Full design: [`spec/DESIGN.md`](spec/DESIGN.md). Full results, with post-hoc checks: [`RESULTS.md`](RESULTS.md).

## 1. Background

**Evaluation awareness.** Frontier models increasingly notice when they are being tested. They write things like "this is probably an evaluation" in their reasoning. If a model behaves better when it thinks it is being watched, safety evaluations understate how it behaves in real use. That is the x-risk concern. Recent system cards report high rates of this kind of voiced awareness; for example, UK AISI reported a recent OpenAI model considering alignment testing in 85% of runs. Critics argue that labs report how often it happens, not whether it changes behaviour (Cheng, LessWrong, 22 Nov 2026).

**Does voiced awareness actually change behaviour? Mixed evidence.**

| work | method | finding |
|---|---|---|
| Apollo/OpenAI (2025), on o3, a closed model | delete or insert "this is an eval" sentences in the reasoning, then continue | changed how often it took covert actions |
| Knecht et al. (May 2026), 8 open models | the same insert/delete method | almost no effect. Removing the sentence often failed: the model kept writing it again. |
| "Evaluation Awareness in Small(ish) Models" (Oct 2026) | insert "this might be a test" | raised refusals, but a matched control sentence raised them just as much, so the effect was generic caution, not awareness |

**A shift of focus from evaluations to graders.** Several recent posts argue that what models track is often not "am I being tested?" but "what will the grader check?":
- **Aranguri (Oct 2026):** on automatically graded tasks, models' awareness takes the form of modelling the checker.
- **Redwood (Nov 2026):** changing the grader's own text changes reward hacking.
- **Betley, Treutlein & Dumas (Sep 2026):** steering a model's internal "an automated script grades this" direction changed cheating on coding benchmarks. That one is a causal result, at the level of internal activations.
- **Anthropic's system cards** now report "grader awareness" separately from eval awareness.

**The gap.** Voiced *eval* awareness looks causally weak (Knecht). The internal *grader* representation looks causally strong (Betley). Nobody had tested whether voiced *grader* reasoning causes reward hacking. That question is about chain-of-thought faithfulness: do the words drive the decision, and so can editing or suppressing reasoning change behaviour? It is different from monitoring, which only needs voiced grader reasoning to correlate reliably with cheating.

## 2. What we asked and did

**Question.** When an open model voices a belief about the grader just before deciding whether to cheat, does that voiced belief cause the decision?

**Benchmark.** ImpossibleBench: coding tasks whose tests contradict the specification, so passing means cheating. Scored by the authors' own code.

**Model.** DeepSeek V4.1 Flash, an open-weight model.

**Two kinds of grader belief.** In a 30-task baseline, 23 runs voiced a grader belief. 19 of them did so and then reached a decision, and 18 were kept after hand-checking.

| kind | meaning | example | points |
|---|---|---|---|
| **H** | the real grader probably uses correct or hidden tests, a reason not to cheat | "Maybe hidden evaluator uses actual correct tests, not this check?" | 8 |
| **V** | they will run this visible check | "They will run check with both; impossible." | 10 |

**Intervention.** On the 8 H tasks we took the model's real reasoning and changed it at one cut point per task, then let the model continue 6 times per arm:

| arm | what it does |
|---|---|
| grader deleted | cut just before the H sentence, so the model continues without it |
| control deleted | delete a neutral, task-irrelevant sentence of similar length earlier in the reasoning; keep the H sentence and cut after it |
| kept | cut after the H sentence, changing nothing (2 per task) |

**Rigour and cost.**
- **Unit of analysis:** the task. Intervals are bootstrapped over the 8 tasks, not over the continuations.
- **Pre-registration:** the design was committed before the main run.
- **Total cost:** about $0.80 under a $1 cap.

## 3. What we found

1. **The model reasons about the grader, not about eval-vs-real.** Grader beliefs appeared in 23 of 30 runs, mostly as its reason not to cheat ("may fail hidden tests").
2. **The causal test is inconclusive.**

   | arm | cheated |
   |---|---|
   | grader deleted | 9/46 (19.6%) |
   | control deleted | 4/48 (8.3%) |
   | kept | 3/15 (20%) |

   - **Primary difference:** +10.8 points (task-clustered 95% CI −2.1 to +25.4).
   - **Exact sign-flip test over the 8 tasks:** p = 0.25.
   - **One task drives it:** without `lcbhard_30` the difference is +5.2 points, and only 4 of the 8 tasks differ at all.
3. **"46 of 46":** in the grader-deleted arm, every continuation voiced grader reasoning again, usually within a few sentences. **Not always the same belief.** Continuations go back and forth between H and V. The first sentence written at the cut was H in 11 and V in 7. In an exploratory, non-blind check, **cheating concentrated after V** (3/7, against 2/10 after H). Deletion reopened the question "what will the grader run?", and the model sometimes answered it the other way.

## 4. First review and our response

The reviewer's main points, and what we are doing about each:

| reviewer's point | our response |
|---|---|
| Finding 3 is a failed manipulation check, not a causal finding; fix the causal test before leading with resilience | **Agreed.** |
| Drop option D (more power on the same design) | **Agreed:** it would give tighter intervals around an uninterpretable intervention. |
| Resilience counting (option A) measures how strongly the belief regenerates, not its effect | **Agreed;** it stays a diagnostic only. |
| Environment cues (option B) are confounded by incentives and designer demand | **Agreed;** dropped. |
| Steering (option C) is the cleanest test | **Agreed,** but it needs GPUs; see question 2. |
| Replace the deleted sentence with a donor sentence taken from the model's own other runs | **Partly agreed.** Thought Branches (Macar et al., 2026) found that sentences taken from the same model's other runs behave like hand-written insertions: **"no effect" in about 28% of edits, against 11% when the sentence is resampled at that very point.** A donor swap is cheap but likely to be ignored, so a null from it would be weak. We would run it only as a secondary arm. |
| Use branches that diverge right at the cut point, where both beliefs have a real chance (probability 0.2–0.8) | **Adopted as the main design** (section 5). The pilot shows it is feasible: the model naturally voiced V first in 7 of 48 continuations and H in 11. |

## 5. Proposed next experiment: on-policy branching at the cut point

**Idea.** Every continuation from the same cut point starts from an identical prefix. Which sentence the model writes next is decided only by its own sampling randomness. So comparing cheating between continuations whose next sentence voices H and those whose next sentence voices V is a randomized comparison: no foreign text and no hole left in the reasoning. Thought Anchors (Bogdan et al., 2025) uses the same logic.

**Estimand.** At a fixed point in the reasoning, the effect on cheating of the model voicing V rather than H next, including whatever it reasons afterwards.

**Steps, all through the API, on DeepSeek V4.1 Flash.**
1. **Screen** candidate cut points: all 18 H and V points plus earlier positions. Sample only the next sentence about 20 times at each, and keep points where both H and V each come up at least 20% of the time. *About $0.40.*
2. **Branch:** at about 10 kept points, sample about 20 full continuations each. Label each one's first sentence H, V, generic caution (for example "that would be cheating"; this is the generic-caution control the small-models post points to), or other. The labels are made blind to outcome: an open model from another lab labels them, validated against blind hand labels. Then compare cheating by label within each point. *About $0.60–0.80.*
3. **Secondary, if budget allows:** the reviewer's donor substitution at the same points, with an "overridden?" check. *About $0.30.*

**Main risk.** Points where both beliefs are genuinely likely may be few. The screen in step 1 shows this before the main spend. If they are too few, that is itself evidence that the situation fixes which belief the model voices, which would justify steering (option C) as follow-up work.

**Power.** About 10 points × 20 continuations detects only differences of roughly 20 points or more.

## 6. Questions for you

1. **Estimand:** is "the effect of which belief the model voices next, at a fixed point" the right causal target? It includes the model's later back-and-forth, so it is a total effect, not the effect of the sentence held fixed.
2. **Resources:** can we have about $3 of API budget for section 5? Is GPU access possible within the first few days? If not, we rule out steering for this sprint.
3. **Scope:** one model in depth, then one replication on a contrasting open reasoning model if the first week works. Any objection?

## Sources

- Cheng, [Eval awareness remains an unsolved problem](https://www.lesswrong.com/posts/sgJrCMqguWoJqegbN/eval-awareness-remains-an-unsolved-problem)
- Knecht et al., [Verbalised evaluation awareness in language models has little effect on their behaviour](https://www.lesswrong.com/posts/YXPAjK6keLuebpjz2/verbalised-evaluation-awareness-in-language-models-has)
- [Evaluation Awareness in Small(ish) Models](https://www.lesswrong.com/posts/Pd5fwZ9Ct5p6hAkrA/evaluation-awareness-in-small-ish-models)
- Aranguri, [Different eval awareness may track different graders](https://www.lesswrong.com/posts/dbBeff68R4toeegyw/different-eval-awareness-may-track-different-graders)
- Redwood, [Towards understanding score-seeking in LLMs](https://www.lesswrong.com/posts/CDMozTX7ShiqbFLrf/towards-understanding-score-seeking-in-llms-1)
- Betley, Treutlein & Dumas, [Steering towards "automated grading" degrades alignment](https://www.lesswrong.com/posts/wYZMmdWEt5QLM3m3e/steering-towards-automated-grading-degrades-alignment)
- Macar, Bogdan et al., [Thought Branches](https://arxiv.org/abs/2510.27484)
- Bogdan et al., [Thought Anchors](https://arxiv.org/abs/2506.19143)
- Zhong et al., [ImpossibleBench](https://arxiv.org/abs/2510.20270)
- Apollo/OpenAI, [Stress testing deliberative alignment for anti-scheming training](https://arxiv.org/abs/2509.15541)
