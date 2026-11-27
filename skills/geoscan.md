---
name: stream-parameter-tuning
description: Tune the free parameters of a stream forward model against an observed track within a fixed evaluation budget.
---

Read the task and note the free parameters, their allowed ranges and the evaluation budget.
Use ./evaluate to try parameter pairs. Keep a short table of every pair tried and its score.
Before stopping, write answer.json with the pair you judge best, in the requested format.

## Scan the wide-range parameter in equal ratios before refining anything

A parameter whose allowed range spans more than a factor of ten (here the dissolution time) is scanned in equal ratios, never in equal steps. Its first scan covers the whole allowed range, both bounds included, with neighbouring values a factor of about 2 apart (7 values for a range of 75x). Do not refine this parameter until that scan is complete: the best region is often near an end of the range, which a search that starts in the middle never visits.

Order of work for two parameters and about 20 evaluations:
1. Position first, coarsely: about 5 evenly spaced values across its range, with the time held at the geometric middle of its range. This only has to find the right region.
2. The full equal-ratio time scan at the best position from step 1.
3. If the best time is more than a factor of 3 away from the time used in step 1, that position scan was made at a wrong time and can mislead: repeat it coarsely at the new best time.
4. Refine by bracketing, one parameter at a time, holding the other at its current best value. For position, halve the step on each side of the best value. For time, try the geometric midpoints between the best value and each of its neighbours (multiply and divide by the square root of the current ratio). Alternate between the two, and finish with time ratios of about 1.2 or less and position steps of about 2 degrees or less.

Rules while doing this:
- A best value at the end of what you have scanned is not a minimum. Extend or fill in until the best value has a worse neighbour on each side.
- Differences smaller than about twice seed_scatter are noise. Between such pairs, prefer the one in the middle of the good region.
- Check evaluations_left in every response and never repeat a pair.
