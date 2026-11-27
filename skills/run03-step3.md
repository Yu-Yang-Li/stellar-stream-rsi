---
name: stream-parameter-tuning
description: Tune the free parameters of a stream forward model against an observed track within a fixed evaluation budget.
---

Read the task and note the free parameters, their allowed ranges and the evaluation budget.

**Read the full evaluator output, not just `score_total`.** After each call extract:
- `score_by_channel`: usually one channel carries most of the total and best constrains the parameters; near-noise channels should not drive decisions.
- `residuals_in_sigma`: use the sign and any coherent trend along the stream as direction. A one-sided density excess/deficit or monotone drift implies a specific parameter is too large or too small; a model peak at the wrong stream position points at the progenitor coordinate, while residuals offset coherently across bins point at the time parameter.
- `seed_scatter`: the noise floor. Differences comparable to it are not real improvements; prefer candidates that beat neighbours by more than the scatter, or the centre of a bracketed basin when top candidates differ by less than about one or two seed scatters.
- `evaluations_left`: re-check every call; never waste a call on a duplicate pair, and check for an `"error"` key or missing fields before indexing.
Use ./evaluate to try parameter pairs. Keep a short table of every pair tried and its score.

## Search procedure (budget-limited, coarse-to-fine)
- Before spending budget, inspect the evaluator and directory: confirm output fields, parameter order, allowed ranges, and how `./evaluate` is called.
- Start with a coarse, space-filling design rather than an axis-along walk near the center. For two parameters, sample a 3x3 grid (or the four corners plus centre) so that BOTH ends of every allowed range are covered; this prevents missing a global minimum in an under-sampled corner of the box.
- Split the remaining budget into roughly three phases: bracket each axis with low, middle and high values against a baseline of the other parameter to learn direction and roughness; follow the gradient into the best basin; then refine inside that basin with small steps, one axis at a time. Judge the two parameters separately: one is usually sharper, so spend the remaining budget resolving that direction and the local vertex.
- When bracketing, move one parameter while holding the other at the best value so far, and sample on both sides of the current best/basin. This reveals which direction is productive and whether the optimum is interior or at a boundary.
- Fit a local 1-D parabola per axis (or a local 2-D quadratic through the nearest points) to estimate the vertex, then spend an evaluation on the interpolated pair. Do not trust a global fit over sparse coarse samples; it can extrapolate to impossible values. Trust the bracketing and near-basin fit, and prefer to submit a pair you actually measured.
- Keep at least one evaluation in reserve to confirm the pair you intend to submit.
- Record every `(params, score, seed_scatter)` in the table so the final choice is justified by data, not memory.
- If the harness allows, run independent evaluations as background jobs (`&` ... `wait`), writing each result to its own file so several ~10 s calls overlap without losing output. Parse saved JSON with a script rather than hand-splitting output strings.
Before stopping, write answer.json with the pair you judge best, in the requested format.

## Boundaries, noise, and coupling
### Boundaries and extrapolation
- Smooth improvement toward the edge of an allowed range does NOT mean the true value is at the edge; the true optimum is frequently interior. Before concluding an edge is optimal, sample adjacent interior points at fine spacing and confirm the score curve actually turns over.
- If the score keeps falling as you move toward one end of a range, the minimum is probably beyond your last sample: spend the remaining evaluations stepping further into that unexplored region rather than fitting a curve and submitting a pair you never measured.
- Prefer a pair you have actually evaluated inside a well-sampled basin over a boundary point or an unmeasured extrapolation. Only submit an unmeasured pair as a small interpolation between two measured points in the same basin, and only if the budget is truly exhausted. Do not nudge or extrapolate the answer one step beyond your best measured point in the hope of improving it.

### Noise and flat basins
- Compare every score difference against seed_scatter: gaps smaller than the scatter are not real signal. When several pairs lie within about one seed_scatter of each other, treat the region as a flat basin and submit its middle rather than a noisy edge minimum.
- The score is computed on shown bins but the answer is graded on unseen bins. Avoid overfitting to a razor-thin score minimum; a robust interior point in a broad low-score basin generalizes better.
- After convergence, check the residuals: a genuine optimum leaves residuals near zero and structureless across all channels. Persistent systematic structure in one channel signals the parameters are still off in that direction.

### Parameter coupling
- The parameters interact, so a trend measured at one fixed value of a parameter can be misleading once the other parameter moves. Do not treat coordinate-wise, one-axis-at-a-time scans as independent 1D fits; re-probe promising combinations jointly.
- Read residuals_in_sigma and score_by_channel to see which channel dominates the residual and how its sign and structure change along the stream, and use that to decide where the true minimum lies before committing the last evaluations.
