"""Train targets only: does a coarse position scan find the true position when the time is
still wrong? Position scan at three fixed times. Writes runs/diag-train/pos.json."""
import json, sys
from multiprocessing import Pool
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'kit'))
OUT = ROOT/'runs/diag-train'
POS = [-55., -45., -35., -25., -15., -5.]
TIMES = [41., 173., 730.]

def work(job):
    import evalcore
    target, phi1, t = job
    r = evalcore.evaluate(phi1, t, OUT/'ledgers-pos'/('%s_%d_%d' % (target, phi1, t)), target)
    return dict(target=target, phi1=phi1, t=t, total=r['score_total'], scatter=r['seed_scatter'], ch=r['score_by_channel'])

if __name__ == '__main__':
    truth = json.load(open(str(ROOT/'private/targets/truth.json')))
    names = sorted(k for k in truth if k.startswith('train'))
    with Pool(12) as pool:
        rows = pool.map(work, [(n, p, t) for n in names for t in TIMES for p in POS])
    json.dump(dict(pos=POS, times=TIMES, rows=rows), open(str(OUT/'pos.json'), 'w'), indent=1)
    print('done', len(rows))
