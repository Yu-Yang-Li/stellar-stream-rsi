"""Synthetic GD-1-like targets with hidden parameters, and a coarse landscape scan.

    make_targets.py targets   # 1 calibration + 8 training + 4 selection targets
    make_targets.py scan      # 11 x 6 grid on the real track and on the calibration target
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np

PRIVATE = Path(__file__).resolve().parents[1]/'private'
ROLES = [('calib', 1), ('train', 8), ('select', 4)]
GRID_PHI1 = [-55., -50., -45., -40., -35., -30., -25., -20., -15., -10., -5.]
GRID_T = [30., 60., 120., 240., 480., 960.]


def make_target(job):
    import simulate
    name, phi1, t_end = job
    model, _, _ = simulate.run(phi1, t_end, [101, 102, 103])
    np.savez(str(PRIVATE/'targets'/(name+'.npz')), **{k: model[k] for k in ('density', 'phi2', 'pm1', 'pm2')})
    return name


def scan_point(job):
    import simulate, scoring
    target_name, phi1, t_end = job
    target = dict(np.load(str(PRIVATE/'targets'/(target_name+'.npz')))) if target_name != 'gd1-real' else None
    model, reps, _ = simulate.run(phi1, t_end, [11, 12, 13])
    track = simulate._setup()['track']
    masks = scoring.split_masks(len(track))
    return dict(target=target_name, phi1_prog_deg=phi1, t_end_myr=t_end,
                search=scoring.score(model, track, masks['search'], target),
                heldout=scoring.score(model, track, masks['heldout'], target),
                search_per_seed=[scoring.score(r, track, masks['search'], target)['total'] for r in reps])


if __name__ == '__main__':
    if sys.argv[1] == 'targets':
        (PRIVATE/'targets').mkdir(parents=True, exist_ok=True)
        rng = np.random.RandomState(20261126)
        truth, jobs = {}, []
        for role, count in ROLES:
            for i in range(count):
                name = '{}-{:02d}'.format(role, i)
                phi1 = float(np.round(rng.uniform(-55., -5.), 1))
                t_end = float(np.round(np.exp(rng.uniform(np.log(30.), np.log(1200.))), 0))
                truth[name] = dict(role=role, phi1_prog_deg=phi1, t_end_myr=t_end)
                jobs.append((name, phi1, t_end))
        (PRIVATE/'targets/truth.json').write_text(json.dumps(truth, indent=1))
        with Pool(12) as pool:
            print(pool.map(make_target, jobs))
    elif sys.argv[1] == 'val':
        # 12 validation targets, one per log-spaced stratum of dissolution time.
        rng = np.random.RandomState(20261127)
        truth = json.loads((PRIVATE/'targets/truth.json').read_text())
        edges = np.linspace(np.log(30.), np.log(1200.), 13)
        jobs = []
        for i in range(12):
            name = 'val-{:02d}'.format(i)
            phi1 = float(np.round(rng.uniform(-55., -5.), 1))
            t_end = float(np.round(np.exp(rng.uniform(edges[i], edges[i+1])), 0))
            truth[name] = dict(role='val', phi1_prog_deg=phi1, t_end_myr=t_end)
            jobs.append((name, phi1, t_end))
        (PRIVATE/'targets/truth.json').write_text(json.dumps(truth, indent=1))
        with Pool(12) as pool:
            print(pool.map(make_target, jobs))
    elif sys.argv[1] == 'strat':
        # 8 selection targets for the SkillOpt gate (run 03), one per log-spaced stratum of
        # dissolution time; the original 4 selection targets are mostly above 1000 Myr.
        rng = np.random.RandomState(20261128)
        truth = json.loads((PRIVATE/'targets/truth.json').read_text())
        edges = np.linspace(np.log(30.), np.log(1200.), 9)
        jobs = []
        for i in range(8):
            name = 'strat-{:02d}'.format(i)
            phi1 = float(np.round(rng.uniform(-55., -5.), 1))
            t_end = float(np.round(np.exp(rng.uniform(edges[i], edges[i+1])), 0))
            truth[name] = dict(role='select', phi1_prog_deg=phi1, t_end_myr=t_end)
            jobs.append((name, phi1, t_end))
        (PRIVATE/'targets/truth.json').write_text(json.dumps(truth, indent=1))
        with Pool(8) as pool:
            print(pool.map(make_target, jobs))
    else:
        jobs = [(t, a, b) for t in ('gd1-real', 'calib-00') for a in GRID_PHI1 for b in GRID_T]
        with Pool(12) as pool:
            rows = pool.map(scan_point, jobs)
        (PRIVATE/'scan.json').write_text(json.dumps(rows))
        print(len(rows))

