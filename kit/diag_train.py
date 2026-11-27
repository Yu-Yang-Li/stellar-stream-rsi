"""Train targets only: does a geometric scan of t_end identify the true time, at the true
position and at a fixed central position? Writes runs/diag-train/scan.json."""
import json, sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'kit'))
OUT = ROOT/'runs/diag-train'
TIMES = [float(x) for x in np.round(np.exp(np.linspace(np.log(20.), np.log(1500.), 7)), 0)]

def work(job):
    import evalcore
    target, tag, phi1, t = job
    r = evalcore.evaluate(phi1, t, OUT/'ledgers'/(target+'-'+tag+'-'+str(int(t))), target)
    return dict(target=target, tag=tag, phi1=phi1, t=t, total=r['score_total'], scatter=r['seed_scatter'], ch=r['score_by_channel'])

if __name__ == '__main__':
    truth = json.load(open(str(ROOT/'private/targets/truth.json')))
    names = sorted(k for k in truth if k.startswith('train'))
    jobs = [(n, tag, phi1, t) for n in names for tag, phi1 in (('true', truth[n]['phi1_prog_deg']), ('centre', -30.)) for t in TIMES]
    with Pool(8) as pool:
        rows = pool.map(work, jobs)
    json.dump(dict(times=TIMES, rows=rows), open(str(OUT/'scan.json'), 'w'), indent=1)
    print('done', len(rows))
