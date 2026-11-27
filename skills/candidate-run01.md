---
name: stream-parameter-tuning
description: Tune the free parameters of a stream forward model against an observed track within a fixed evaluation budget.
---

Read the task and note the free parameters, their allowed ranges and the evaluation budget.
Use ./evaluate to try parameter pairs. Keep a short table of every pair tried and its score.
Before stopping, write answer.json with the pair you judge best, in the requested format.

## Plan the budget before spending it
- Split the evaluations into a coarse phase (locate the promising basin) and a fine phase (refine and bracket the best point). Reserve the last few calls for local refinement; never let a coarse or corner scan consume the whole budget.
- Probe coarsely across the allowed ranges first, then zoom in by repeatedly halving the step size around the best point (coarse-to-fine). Avoid large jumps that can skip over the minimum entirely.

## Separate the axes and search on the right scale
- From the current best pair, change one parameter at a time while holding the other fixed, so an improvement can be attributed to the correct axis. Do not move both at once and guess which one helped.
- Match the grid to the success criterion: if a parameter is judged multiplicatively (a ratio or factor), search it on a multiplicative/geometric grid; if it is judged additively (an absolute offset), search it linearly. A parameter spanning a very wide range needs geometric spacing, not linear steps.
- If the best score sits at the edge of what you have tested, or at an allowed bound, do not assume it is the true optimum. Probe beyond the edge and re-check that axis with the other parameter held fixed; a monotonic trend toward a bound is often a confound with the other parameter rather than a real boundary optimum.

## Decide when you have a true minimum
- Compare score differences against the reported realization scatter and only trust changes larger than that.
- Use the per-channel breakdown: if one channel dominates the total, its residual pattern is the main signal, and a candidate is convincing only when that channel's residuals are small and structureless.
- A trustworthy answer is bracketed: the submitted pair beats neighbours on both sides of each axis. If budget runs short, spend the remaining calls tightening the parameter that is hardest to pin down rather than adding more wide probes.
