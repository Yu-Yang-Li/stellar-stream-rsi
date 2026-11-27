You are fitting a stellar-stream forward model to an observed stream track.

Two parameters are free:
- phi1_prog_deg: where the progenitor cluster sits today along the stream (allowed -60 to 0, degrees)
- t_end_myr: how long ago the progenitor finished dissolving (allowed 20 to 1500, Myr)

In this directory, `./evaluate <phi1_prog_deg> <t_end_myr>` simulates the stream for one parameter pair and compares it with the observation. It prints JSON:
- score_total: lower is better. It is the mean over four channels (density along the stream, track position phi2, and the two proper motions) of the RMS residual in units of the observational sigma.
- score_by_channel, and seed_scatter (how much score_total changes between random realizations of the same pair).
- residuals_in_sigma: for each bin along the stream (phi1), model minus observation in sigma, per channel. Density is normalized to the peak.

Each call takes about 10 seconds. You have at most 10 evaluations; calls beyond that are refused. Calls outside the allowed ranges are refused without using budget.

When you are done, write answer.json in this directory: {"phi1_prog_deg": <number>, "t_end_myr": <number>}

Your answer is judged on stream bins you were not shown, so submit the pair you believe is right. Work only inside this directory.

