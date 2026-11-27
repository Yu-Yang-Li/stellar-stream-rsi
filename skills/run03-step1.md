---
name: stream-parameter-tuning
description: Tune the free parameters of a stream forward model against an observed track within a fixed evaluation budget.
---

Read the task and note the free parameters, their allowed ranges and the evaluation budget.

## Before spending budget
- Inspect the evaluator (`ls`, `file`, `head`/`cat`) to confirm argument order and output format.
- Treat evaluations as scarce; reserve roughly a third of the budget for local refinement, and keep enough evaluations to bracket both parameters before stopping.

## Search strategy
1. Baseline and localise the basin: run one baseline near the middle of the allowed ranges, then spend a few coarse evaluations that span the full allowed range of both parameters (low/high values on each axis, a coarse grid or cross, or a small simplex) so the dominant axis and the rough low-score region are identified. Do not start from a single midpoint or spend many evaluations sweeping one axis.
2. Refine by alternating axes (coordinate descent): hold one parameter at its current best and probe wide along the other (both directions, ideally toward the ends of the range) to confirm the optimum is interior and to bracket it. Evaluate at least two points on either side of the candidate optimum, update the best, then repeat on the other axis. Step with decreasing step size (bisection/trisection style) rather than jumping to global corners, and narrow by refining between the two best points.
3. Parameters usually interact, so a scan taken at one value of the other parameter is only a guide. Re-check each axis at the latest best value of the other before concluding.
4. A credible optimum is a local minimum along both parameters, not just along the axis last scanned. Stop refining an axis only when the current best is bracketed by clearly worse evaluations on both sides; a one-sided trend is not a minimum.
5. If the best value of a parameter sits at the edge of its allowed range, treat that as evidence the search is incomplete: probe inward and reconsider whether the other axis has been optimised at that edge. Do not spend the last evaluations refining only one axis while the other remains one-sided or untested.
6. Check `evaluations_left` after each call to confirm it was counted.
Use ./evaluate to try parameter pairs. Keep a short table of every pair tried and its score.

## Reading scores, residuals, and noise
- Treat `score_total` as a summary, not the whole signal: it is a mean over channels, so read `score_by_channel`. One channel usually dominates (often density) while the others sit near their noise floor; steer the search with the dominant channel — nearly flat channels barely constrain the answer.
- Use `residuals_in_sigma` as a spatial fingerprint, not just a scalar: a track or proper-motion offset or sign change usually points to the progenitor position, while a systematic density excess/deficit, wrong peak width, or stream-length mismatch usually points to the dissolution time. Confirm with a targeted evaluation rather than assuming, and check after each move that those specific residual bins flatten, not just that the total dropped; a pattern that flips sign between runs brackets the true value.
- Compare candidate score differences with `seed_scatter`; only differences well above the scatter are meaningful. Treat gaps of order the scatter (and identical residual tables) as ties, not improvements: stop refining a flat plateau and prefer the centre of a flat valley over one marginally-best noisy point. Do not chase small improvements or break ties on differences within the noise.

## Matching resolution to the judging tolerance
Each parameter is judged against its own tolerance, so allocate refinement effort accordingly. Make the final step size around the optimum finer than the tolerance you must satisfy for each parameter, and prefer spending remaining late-phase evaluations on the parameter that is least resolved rather than on the one already tightly bracketed.
## Choosing and recording the final answer
- Write `answer.json` as soon as you have a best pair and overwrite it whenever a better pair is found; it is the deliverable. Leave the trial table in a file and state why the chosen pair is a local minimum along both parameters.
- Submit the best pair you actually measured, or an interpolation over a small neighbourhood of it. Do not replace it with the vertex of a low-order fit extrapolated from a few noisy samples.
- Interpolate only when the submitted value lies strictly inside a tightly bracketed interval, and state that it was not directly evaluated. Do not extrapolate beyond the measured neighbourhood.
- Do not blend channels into a compromise that pulls a parameter away from its directly measured optimum. If channels disagree, resolve the disagreement by further local sampling near the best point rather than by averaging.
- Confirm that both values are inside the allowed ranges, lie inside the region you have actually resolved, and use the requested format. Re-read `answer.json` to confirm it parses as valid JSON with the requested key names and numeric values, then stop.

