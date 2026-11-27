"""Fixed-algorithm baselines at the agent's budget: baselines.py <budget> <target> [<target> ...]

random: uniform points in (phi1, log t_end). nelder-mead: scipy simplex from the box centre.
Both submit the evaluated pair with the lowest search score.
"""
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np

RUNS = Path(__file__).resolve().parents[1]/'runs'/os.environ.get('BASELINE_DIR', 'baselines')
LO_T, HI_T = np.log(20.), np.log(1500.)


def to_params(u):
    u = np.clip(u, 0., 1.)
    return float(-60.+60.*u[0]), float(np.exp(LO_T+(HI_T-LO_T)*u[1]))


def run(job):
    import evalcore
    from scipy.optimize import minimize
    method, target, budget, index = job
    run_dir = RUNS/method/target
    if (run_dir/'result.json').exists():
        return json.loads((run_dir/'result.json').read_text())

    def f(u):
        r = evalcore.evaluate(*to_params(u), ledger=run_dir/'ledger', target_name=target, budget=budget, label=method)
        return r.get('score_total', 1e3)
    if method == 'random':
        for u in np.random.RandomState(1000+index).uniform(size=(budget, 2)):
            f(u)
    else:
        minimize(f, [.5, .5], method='Nelder-Mead',
                 options=dict(maxfev=budget, initial_simplex=[[.5, .5], [.75, .5], [.5, .75]]))
    best = evalcore.ledger_summary(run_dir/'ledger')['best_search']
    result = evalcore.final_score(target, best['phi1_prog_deg'], best['t_end_myr'])
    result.update(evalcore.ledger_summary(run_dir/'ledger'), method=method)
    (run_dir/'result.json').write_text(json.dumps(result, indent=1))
    return result


if __name__ == '__main__':
    budget = int(sys.argv[1])
    jobs = [(m, t, budget, i) for i, t in enumerate(sys.argv[2:]) for m in ('random', 'nelder-mead')]
    with Pool(12) as pool:
        for r in pool.imap_unordered(run, jobs):
            print(json.dumps({k: r.get(k) for k in ('method', 'target', 'hard', 'soft', 'phi1_error_deg', 't_end_ratio', 'evaluations')}), flush=True)

