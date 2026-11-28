 your review. Results of your two checks, and what I need from you

Your checks:
- Clustering: the interval was already clustered by task (8 clusters). Stricter checks weaken it further. The exact sign-flip test over the 8 tasks gives p = 0.25. Without the one task that drives it, the effect drops from +10.8 to +5.2 points, and only 4 of the 8 tasks differ at all.
- Valence: you were right. Grader reasoning came back in all 46 continuations, but not always as the same belief. The model goes back and forth between "hidden tests check the real spec" (H) and "they'll run this exact check" (V). The first sentence after the cut was H in 11 and V in 7, and cheating concentrated after V (3/7 against 2/10). That's exploratory: I labelled the sentences with outcomes visible.

What I'm proposing: your "branches that diverge right at the cut point" idea becomes the main design. At a fixed cut point, the model's own sampling decides whether it voices H or V next, so comparing cheating between those branches is randomized and on-policy. A cheap screen first finds cut points where both beliefs have at least a 20% chance. Donor substitution becomes a secondary arm only: Thought Branches found sentences from the model's own other runs are ignored about as often as hand-written ones ("no effect" in about 28% of edits, against 11% for resampled sentences).

What I need you to decide:

1. Estimand. The branching comparison measures the total effect of which belief the model voices next, including its later back-and-forth. It doesn't hold the sentence fixed. Is that an acceptable primary target, or do you need a controlled direct effect? If you need the direct effect, that pushes us toward steering.
2. Go/no-go threshold for the screen. I propose: proceed only if at least 8 cut points have both H and V at 20% or more. Otherwise stop, and report that the situation decides which belief the model voices. Is 8 points at 20% the right bar?
3. Category definitions. H, V, generic caution (e.g. "that would be cheating", the control for the small-models generic-caution confound), and other. Are these the right categories, especially whether generic caution adequately rules out that confound?
4. Primary test. With about 10 clusters I propose the exact sign-flip test over cut points as the primary test, with the bootstrap interval as a description only. Agree?
5. Earlier cut points. Should the screen include positions before the model first notices the contradiction, as you suggested? That changes the question from "given it's considering the grader" to "whether it considers the grader at all". I'd keep it to the existing points unless you think otherwise.

Once these are settled I'll write them into the design as a dated entry before running anything.