---
name: stream-parameter-tuning
description: Tune the free parameters of a stream forward model against an observed track within a fixed evaluation budget.
---

Read the task and note the free parameters, their allowed ranges and the evaluation budget.
Run ./evaluate **sequentially** and keep a table of every pair tried: both values, score_total, and the worst residuals_in_sigma bins. Concurrent/parallel calls still consume budget but may return no output (wasted evaluations).

- Map the whole space before refining: start at the centre of the box and spend roughly the first half of the budget spreading points across each parameter's full allowed range (sweeping one axis at a time from the baseline, plus the box extremes where useful), so at least one tested point falls near the optimum on every axis. Sample t_end on a log scale (its tolerance is multiplicative) so consecutive values differ by no more than the tolerance factor; sample phi1 roughly uniformly.
- Never conclude a bound is optimal just because score falls monotonically toward it: a best point on a limit, or an axis that looks uniformly bad, means you have not found the basin—move the other parameter and probe the interior.
- Refine only inside the interval between the two evaluated neighbours that bracket the current best (sample the wider gap first), shrinking the bracket step by step. A quadratic/vertex fit is trustworthy only once the minimum is bracketed on both sides, never at a range edge, and only when the local curvature clearly exceeds seed_scatter; a global quadratic over the whole box is frequently a saddle.
- Reserve about two or three evaluations to bracket and tighten both parameters around the final best, rather than spending the whole budget along a single axis.
Before stopping, write answer.json with the pair you judge best, in the requested format.

