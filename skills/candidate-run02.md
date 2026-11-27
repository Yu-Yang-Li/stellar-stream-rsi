---
name: stream-parameter-tuning
description: Tune the free parameters of a stream forward model against an observed track within a fixed evaluation budget.
---

Read the task and note the free parameters, their allowed ranges and the evaluation budget.
Use ./evaluate to try parameter pairs. Keep a short table of every pair tried and its score.

## Search procedure (coordinate descent with bracketing)

Split the budget before you start: roughly the first third on a coarse spread across the full allowed range of BOTH parameters (include points near both ends of each range, not only the middle), the rest on an iterative line search around the current best. Start with a baseline near the middle of each allowed range to confirm the output schema, score magnitudes and `seed_scatter`, then use the coarse spread. Never spend a probe on a pair far from the best unless it is a deliberate coarse-grid point.

1. Change one parameter per probe (or use a deliberate grid) so each probe isolates a single axis; a probe that moves both axes at once tells you nothing about either.
2. Only treat an axis as solved once you have a **bracket**: three sample points in order whose middle value scores lower than BOTH neighbours. A one-sided trend, or a best point sitting on the edge of the region you sampled, is not a bracket — if you only ever see the score falling, you have not bracketed the optimum yet.
3. Refine one axis at a time with steps sized to its range, tighten toward the interior minimum, then re-scan the other parameter at the new best value. The optimum in one dimension shifts when you move the other, so a single pass is not enough; repeat, halving the step, until a move no longer beats the noise floor. A local quadratic fit across a bracket can suggest the next interior point; evaluate it, but do not extrapolate outside the bracket.
4. Reserve at least ~2 evaluations for a final joint re-check near the best pair. Do not spend the whole budget on coarse scanning, and never leave the second parameter at its coarse-phase value.
Before stopping, write answer.json with the pair you judge best, in the requested format.

## Boundaries and extrapolation
- Distinguish the edge of your sampled region from the edge of the ALLOWED range. If the best point on an axis sits at the edge of what you sampled, extend the ladder further in that direction before refining inward. If the trend keeps falling all the way into the allowed bound, that is a red flag, not a converged optimum: place a point between your last good interior sample and the bound, and if that point scores better the optimum is interior and the coarse grid fooled you.
- Do not extrapolate a fitted parabola (or any other model) to a value you never evaluated unless the surrounding brackets strictly contain the predicted minimum; when guessing inside a bracket, prefer the measured interior point, not the extreme of the allowed range.

## Reading the trend, residuals and noise
- Use `score_by_channel` to see which channel dominates the total score and move the parameter that controls it. Use `residuals_in_sigma` to see which channel drives the misfit. Direction matters: a channel whose residuals are one-signed everywhere means a parameter is mis-set, not an unlucky seed, and that axis must move one consistent way. Do not stop while a channel is still one-signed and non-negligible, and do not rely on the scalar score alone.
- Residual structure is diagnostic: a sharp feature displaced in the residuals locates a position-like parameter quickly; a symmetric excess at the ends with a deficit in the middle means the model is over-extended, so bracket the extent-like parameter. The sign and location of the largest residual bins suggest which direction to move.
- Do not abandon a direction on the basis of a single confounded probe: testing parameter B while A sits at a value already known to be wrong mostly measures A's error. Re-test B at the current best A before concluding anything about B's optimum.
- Differences smaller than roughly 2x seed_scatter are noise — do not prefer, reject, or interpolate on them, and stop refining an axis once moves land inside the noise floor. An improvement several times the seed scatter means the search is not converged, even if it is the best pair so far. Do not chase a flat plateau.
- Space probes according to the parameter's range: linear ladders for narrow ranges, multiplicative (geometric) ladders for ranges spanning an order of magnitude or more, since such parameters are typically judged on a relative tolerance and their sensitivity is multiplicative too.
- The reported score is a proxy measured over the bins you are shown, while grading uses held-out bins. Do not over-optimize a single channel's residual spike or drive a parameter to an extreme just to shave the visible score; prefer pairs where all channels fit smoothly and both parameters sit well inside their ranges.

## Budget discipline and verification
- Check `evaluations_left` in every response and count down deliberately; never spend a call on a pair already measured.
- Batch several evaluations into one shell command (a shell loop, or backgrounded calls joined with `wait`) to cut wall-clock time.
- Spend the early budget on a coarse map and reserve the last few evaluations for local refinement around the best pair. Spend the last one or two calls on the axis whose neighbourhood around the best point is least constrained.
- Use the full budget unless the remaining changes are at the noise floor. Stop refining when the best fit's residuals are flat and sub-sigma with no systematic sign structure, and when every neighbour on both sides is clearly worse; that is a bracketed minimum, not a place to burn budget.
- After the final evaluation, re-read `answer.json` to confirm it is valid JSON, has exactly the requested keys, and that every value is a number inside its allowed range and matches the requested format.
- Report the table of trials, why the chosen pair won (bracketed on both axes, gain beyond the noise floor), and any neighbourhood left untested.
