"""Shared evaluation: one budgeted search evaluation, and the final scoring of an answer."""
import fcntl
import json
import time
from pathlib import Path
import numpy as np
import simulate
import scoring

PRIVATE = Path(__file__).resolve().parents[1]/'private'
SEARCH_SEEDS = [11, 12, 13]
FINAL_SEEDS = [21, 22, 23]
ALLOWED = {'phi1_prog_deg': simulate.PHI1_RANGE, 't_end_myr': simulate.T_END_RANGE}
# Success on a synthetic target, fixed before any agent or baseline run.
HARD_PHI1_DEG = 2.0
HARD_T_RATIO = 1.25
SOFT_PHI1_DEG = 10.0
SOFT_T_RATIO = 4.0


def load_target(name):
    return None if name == 'gd1-real' else dict(np.load(str(PRIVATE/'targets'/(name+'.npz'))))


def evaluate(phi1, t_end, ledger, target_name, budget=0, label=''):
    ledger = Path(ledger)
    ledger.mkdir(parents=True, exist_ok=True)
    log = ledger/'evaluations.jsonl'
    target = load_target(target_name)
    with open(str(ledger/'lock'), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        used = sum(1 for _ in open(str(log))) if log.exists() else 0
        if budget and used >= budget:
            return {'error': 'evaluation budget exhausted', 'used': used, 'budget': budget}
        try:
            model, reps, seconds = simulate.run(phi1, t_end, SEARCH_SEEDS)
        except ValueError as exc:
            return {'error': str(exc), 'allowed': ALLOWED, 'evaluations_left': budget-used if budget else None}
        track = simulate._setup()['track']
        masks = scoring.split_masks(len(track))
        search = scoring.score(model, track, masks['search'], target)
        heldout = scoring.score(model, track, masks['heldout'], target)
        per_seed = [scoring.score(r, track, masks['search'], target)['total'] for r in reps]
        with open(str(log), 'a') as f:
            f.write(json.dumps(dict(index=used+1, label=label, phi1_prog_deg=phi1, t_end_myr=t_end,
                                    search=search, heldout=heldout, search_per_seed=per_seed,
                                    seconds=round(seconds, 2), unix=time.time()))+'\n')
    return dict(evaluation=used+1, evaluations_left=(budget-used-1) if budget else None,
                phi1_prog_deg=phi1, t_end_myr=t_end, score_total=round(search['total'], 4),
                score_by_channel={k: round(v, 3) for k, v in search.items() if k != 'total'},
                seed_scatter=round(float(np.std(per_seed)), 4),
                residuals_in_sigma=scoring.residual_table(model, track, masks['search'], target))


def final_score(target_name, phi1, t_end):
    target = load_target(target_name)
    model, _, _ = simulate.run(phi1, t_end, FINAL_SEEDS)
    track = simulate._setup()['track']
    masks = scoring.split_masks(len(track))
    out = dict(target=target_name, status='scored', phi1_prog_deg=phi1, t_end_myr=t_end,
               heldout=scoring.score(model, track, masks['heldout'], target),
               search=scoring.score(model, track, masks['search'], target))
    if target is not None:
        truth = json.loads((PRIVATE/'targets/truth.json').read_text())[target_name]
        dphi = phi1-truth['phi1_prog_deg']
        lr = float(np.log(t_end/truth['t_end_myr']))
        out.update(phi1_error_deg=round(dphi, 3), t_end_ratio=round(float(np.exp(lr)), 4),
                   hard=int(abs(dphi) <= HARD_PHI1_DEG and abs(lr) <= np.log(HARD_T_RATIO)),
                   soft=round(float(1-.5*min(1., abs(dphi)/SOFT_PHI1_DEG)-.5*min(1., abs(lr)/np.log(SOFT_T_RATIO))), 4))
    return out


def ledger_summary(ledger):
    log = Path(ledger)/'evaluations.jsonl'
    rows = [json.loads(line) for line in open(str(log))] if log.exists() else []
    best = min(rows, key=lambda r: r['search']['total']) if rows else None
    return dict(evaluations=len(rows),
                best_search=None if best is None else dict(phi1_prog_deg=best['phi1_prog_deg'], t_end_myr=best['t_end_myr'],
                                                           search_total=best['search']['total']))

