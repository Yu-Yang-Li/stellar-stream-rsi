"""Can the scores the agent sees identify the true parameters within the judging tolerance?

For each synthetic target: scan the dissolution time at the true position (factors of the true
time, including the tolerance edges x0.8 and x1.25) and the position at the true time, score
every point on the agent's search bins with the agent's search seeds, and record where the
minimum falls relative to the truth. A minimum outside the tolerance means a perfect search
on the visible score is judged wrong; a tolerance edge that scores within the seed scatter of
the truth means the score cannot resolve that tolerance.

    identifiability.py [prefix ...]      -> runs/identifiability.json   (default: train strat val)
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
TIME_FACTORS = [1/4., 1/2.5, 1/1.6, 1/1.25, 1/1.1, 1., 1.1, 1.25, 1.6, 2.5, 4.]
POSITION_OFFSETS = [-12., -8., -5., -3., -2., -1., 0., 1., 2., 3., 5., 8., 12.]


def work(job):
    import evalcore
    import scoring
    import simulate
    name, axis, phi1, t_end = job
    target = evalcore.load_target(name)
    model, reps, _ = simulate.run(phi1, t_end, evalcore.SEARCH_SEEDS)
    track = simulate._setup()['track']
    masks = scoring.split_masks(len(track))
    return dict(target=name, axis=axis, phi1_prog_deg=phi1, t_end_myr=t_end,
                search=scoring.score(model, track, masks['search'], target)['total'],
                heldout=scoring.score(model, track, masks['heldout'], target)['total'],
                search_per_seed=[scoring.score(r, track, masks['search'], target)['total'] for r in reps])


if __name__ == '__main__':
    prefixes = sys.argv[1:] or ['train', 'strat', 'val']
    truth = json.loads((ROOT/'private/targets/truth.json').read_text())
    names = sorted(n for n in truth if n.split('-')[0] in prefixes)
    jobs = []
    for name in names:
        phi1, t_end = truth[name]['phi1_prog_deg'], truth[name]['t_end_myr']
        times = sorted({float(np.clip(round(t_end*f, 1), 20., 1500.)) for f in TIME_FACTORS})
        positions = sorted({float(np.clip(phi1+o, -60., 0.)) for o in POSITION_OFFSETS})
        jobs += [(name, 'time', phi1, t) for t in times] + [(name, 'position', p, t_end) for p in positions]
    with Pool(6) as pool:
        rows = pool.map(work, jobs)
    (ROOT/'runs').mkdir(exist_ok=True)
    (ROOT/'runs/identifiability.json').write_text(json.dumps(dict(truth={n: truth[n] for n in names}, rows=rows), indent=1))
    print('done', len(rows))
