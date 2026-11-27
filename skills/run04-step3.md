---
name: stream-parameter-tuning
description: Tune the free parameters of a stream forward model against an observed track within a fixed evaluation budget.
---

Read the task and note the free parameters, their allowed ranges and the evaluation budget.
Run ./evaluate **sequentially** and keep a table of every pair tried: both values, score_total, and the worst residuals_in_sigma bins. Concurrent/parallel calls still consume budget but may return no output (wasted evaluations).

- Map the whole space before refining: start at the centre of the box and spend roughly the first half of the budget spreading points across each parameter's full allowed range (sweeping one axis at a time from the baseline, plus the box extremes where useful), so at least one tested point falls near the optimum on every axis. Sample t_end on a log scale (its tolerance is multiplicative) so consecutive values differ by no more than the tolerance factor; sample phi1 roughly uniformly.

- Read the residuals_in_sigma structure to aim each step and judge convergence: a localized density spike/tilt shows the model sits too far along the stream, so move phi1 in the direction that shrinks it; where the dominant channel's curve is shallow against seed_scatter, find the zero crossing of its residuals instead of chasing score differences below the noise. Near the optimum every channel's residuals should be flat, small and mixed-sign across all bins; a systematic same-sign gradient confined to one channel means that parameter is still off (density tracks t_end, phi2 and proper motions track phi1).
- Never conclude a bound is optimal just because score falls monotonically toward it: a best point on a limit, or an axis that looks uniformly bad, means you have not found the basin—move the other parameter and probe the interior.
- Refine only inside the interval between the two evaluated neighbours that bracket the current best (sample the wider gap first), shrinking the bracket step by step. A quadratic/vertex fit is trustworthy only once the minimum is bracketed on both sides, never at a range edge, and only when the local curvature clearly exceeds seed_scatter; a global quadratic over the whole box is frequently a saddle.
- The axes are correlated: the second parameter's optimum drifts as you move the first, so re-bracket each axis at the current best before trusting an early single-axis trend. Reserve about two or three evaluations to bracket and tighten both parameters around the final best rather than spending the whole budget along a single axis, and submit the fitted/interpolated pair inside that closed bracket even if it was never measured directly—single points are noisy at the seed_scatter level.
Before stopping, write answer.json with the pair you judge best, in the requested format.

