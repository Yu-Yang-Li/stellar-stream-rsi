"""Real GD-1: score a (phi1, t_end) grid that reaches down to t_end = 0, the author's
toy model 1 ("disrupting at present"), with two independent sets of three seeds.

    scan_real.py      -> runs/scan-real-t0/scan.json

The agent tasks keep t_end >= 20 Myr; this scan lifts the lower bound in this process only.
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'runs/scan-real-t0'
PHI1 = [-55., -50., -45., -40., -35., -30., -25., -20., -15., -13.5, -10., -5.]
T_END = [0., 2., 5., 10., 20., 30., 50., 100., 200., 500., 550., 1000.]
SEED_SETS = {'a': [11, 12, 13], 'b': [21, 22, 23]}


def work(job):
    import simulate
    import scoring
    simulate.T_END_RANGE = (0., 1500.)
    phi1, t_end = job
    track = simulate._setup()['track']
    masks = scoring.split_masks(len(track))
    masks['all'] = np.ones(len(track), bool)
    row = dict(phi1_prog_deg=phi1, t_end_myr=t_end)
    for name, seeds in SEED_SETS.items():
        model, reps, seconds = simulate.run(phi1, t_end, seeds)
        row[name] = {m: scoring.score(model, track, mask) for m, mask in masks.items()}
        row[name]['per_seed_all'] = [scoring.score(r, track, masks['all'])['total'] for r in reps]
        row[name]['n_particles_bins'] = int(np.nansum(model['count']))
    return row


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(p, t) for p in PHI1 for t in T_END]
    with Pool(12) as pool:
        rows = pool.map(work, jobs)
    json.dump(dict(phi1=PHI1, t_end=T_END, seed_sets=SEED_SETS, rows=rows), open(str(OUT/'scan.json'), 'w'), indent=1)
    print('done', len(rows))
