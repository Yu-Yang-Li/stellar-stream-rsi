"""Full summary of a validation run: summarize_val.py <root>[,<root>...] <baseline_prefix> <out.json> [<baseline_dir>,...]

Reads <root>/<arm>/<target>/r<N>/result.json plus the fixed-algorithm baselines (runs/baselines
by default; a directory named baselines-<x> gives arms <method>-<x>) and writes one JSON with
per-arm rates, time-direction statistics, per-target repeat consistency and paired differences
against every arm of the initial Skill (bootstrap over targets).
"""
import glob
import json
import os
import sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
roots, prefix, out_path = sys.argv[1].split(','), sys.argv[2], sys.argv[3]
baseline_dirs = sys.argv[4].split(',') if len(sys.argv) > 4 else ['baselines']
root = ','.join(roots)
truth = json.load(open(ROOT+'/private/targets/truth.json'))
LOG125 = np.log(1.25)


def load(path, agent):
    r = json.load(open(path))
    ok = r.get('status') == 'scored'
    row = dict(answered=ok, evaluations=r.get('evaluations'))
    if ok:
        lr = float(np.log(r['t_end_ratio']))
        row.update(phi1=r['phi1_prog_deg'], t_end=r['t_end_myr'], dphi=r['phi1_error_deg'], ratio=r['t_end_ratio'],
                   pos_ok=int(abs(r['phi1_error_deg']) <= 2.), time_ok=int(abs(lr) <= LOG125))
    else:
        row.update(pos_ok=0, time_ok=0)
    row['both'] = int(row['pos_ok'] and row['time_ok'])
    # Did the search itself ever try a dissolution time within x1.25 of the truth?
    ledger = os.path.dirname(path)+'/ledger/evaluations.jsonl'
    if agent and os.path.exists(ledger):
        t_true = truth[path.split('/')[-3]]['t_end_myr']
        tried = [json.loads(line) for line in open(ledger)]
        row['tried_true_time'] = int(any(abs(np.log(e['t_end_myr']/t_true)) <= LOG125 for e in tried))
        row['distinct_times_tried'] = len({round(e['t_end_myr'], 1) for e in tried})
        best = min(tried, key=lambda e: e['search']['total'])
        row['best_tried_time_ok'] = int(abs(np.log(best['t_end_myr']/t_true)) <= LOG125)
    if agent:
        d = os.path.dirname(path)
        try:
            row['timed_out'] = bool(json.load(open(d+'/agent-logs/penguin-outcome.json')).get('timed_out'))
            row['tokens'] = json.load(open(d+'/agent-logs/penguin-cost-by-model.json'))['summary']['total']['total']
        except Exception:
            pass
        # Attempts where the harness refused to start (no agent turn, no evaluation); retried.
        row['invalid_attempts'] = len(glob.glob(d+'.*invalid-*'))
    return row


arms = {}
for one_root in roots:
    for path in sorted(glob.glob(one_root+'/*/*/r[0-9]/result.json')):
        arm, target = path.split('/')[-4], path.split('/')[-3]
        arms.setdefault(arm, {}).setdefault(target, []).append(load(path, True))
for bdir in baseline_dirs:
    for method in ('nelder-mead', 'random'):
        for path in sorted(glob.glob(ROOT+'/runs/'+bdir+'/'+method+'/'+prefix+'*/result.json')):
            arms.setdefault(method+bdir[len('baselines'):], {}).setdefault(path.split('/')[-2], []).append(load(path, False))

targets = sorted({t for a in arms.values() for t in a}, key=lambda t: truth[t]['t_end_myr'])
thirds = np.array_split(np.array(targets), 3)
strata = dict(short=list(thirds[0]), middle=list(thirds[1]), long=list(thirds[2]))


def count(rows, key):
    return [int(sum(x[key] for x in rows)), len(rows)]


def arm_summary(arm):
    rows = [x for rs in arms[arm].values() for x in rs]
    lrs = np.array([np.log(x['ratio']) for x in rows if x['answered']])
    s = dict(trials=len(rows), no_answer=sum(not x['answered'] for x in rows),
             timed_out=sum(bool(x.get('timed_out')) for x in rows),
             invalid_attempts=sum(x.get('invalid_attempts', 0) for x in rows),
             both=count(rows, 'both'), position=count(rows, 'pos_ok'), time=count(rows, 'time_ok'),
             time_by_stratum={k: count([x for t in m for x in arms[arm].get(t, [])], 'time_ok') for k, m in strata.items()},
             both_by_stratum={k: count([x for t in m for x in arms[arm].get(t, [])], 'both') for k, m in strata.items()},
             too_long=int((lrs > LOG125).sum()), too_short=int((lrs < -LOG125).sum()),
             median_submitted_over_true=float(np.exp(np.median(lrs))),
             median_error_factor=float(np.exp(np.median(np.abs(lrs)))),
             median_error_factor_of_misses=float(np.exp(np.median(np.abs(lrs[np.abs(lrs) > LOG125])))) if (np.abs(lrs) > LOG125).any() else None,
             median_abs_position_error_deg=float(np.median([abs(x['dphi']) for x in rows if x['answered']])))
    toks = [x['tokens'] for x in rows if 'tokens' in x]
    answered = [x for x in rows if x['answered']]
    s['answered_only'] = dict(both=count(answered, 'both'), position=count(answered, 'pos_ok'), time=count(answered, 'time_ok'))
    s['time_direction_by_stratum'] = {}
    for k, m in strata.items():
        l = np.array([np.log(x['ratio']) for t in m for x in arms[arm].get(t, []) if x['answered']])
        s['time_direction_by_stratum'][k] = dict(too_long=int((l > LOG125).sum()), too_short=int((l < -LOG125).sum()),
                                                 median_submitted_over_true=float(np.exp(np.median(l))))
    if toks:
        s.update(tokens_total=int(sum(toks)), tokens_median=int(np.median(toks)))
    probed = [x for x in rows if 'tried_true_time' in x]
    if probed:
        missed = [x for x in probed if not x['time_ok']]
        s.update(median_distinct_times_tried=float(np.median([x['distinct_times_tried'] for x in probed])),
                 time_misses=len(missed),
                 time_misses_never_tried_true_time=sum(not x['tried_true_time'] for x in missed),
                 time_misses_tried_but_not_chosen=sum(x['tried_true_time'] for x in missed),
                 time_misses_where_best_tried_was_right=sum(x['best_tried_time_ok'] for x in missed))
    # how many targets were right in 0,1,2,3 of their repeats
    for key in ('both', 'time_ok'):
        hist = {}
        for rs in arms[arm].values():
            k = '{}/{}'.format(sum(x[key] for x in rs), len(rs))
            hist[k] = hist.get(k, 0) + 1
        s['targets_by_repeats_right_'+key] = dict(sorted(hist.items()))
    return s


def per_target(arm, key):
    return {t: float(np.mean([x[key] for x in rs])) for t, rs in arms[arm].items()}


rng = np.random.RandomState(0)


def paired(base, other):
    common = sorted(set(arms[base]) & set(arms[other]))
    res = dict(targets=len(common))
    for label, key in (('both', 'both'), ('time', 'time_ok'), ('position', 'pos_ok')):
        a, b = per_target(base, key), per_target(other, key)
        d = np.array([b[t]-a[t] for t in common])
        boot = d[rng.randint(0, len(d), size=(20000, len(d)))].mean(axis=1)
        res[label] = dict(diff=float(d.mean()), lo=float(np.percentile(boot, 2.5)), hi=float(np.percentile(boot, 97.5)),
                          up=int((d > 1e-9).sum()), same=int((np.abs(d) <= 1e-9).sum()), down=int((d < -1e-9).sum()))
    return res


summary = dict(root=root, criteria='position within 2 deg and time within x1.25',
               targets=[dict(target=t, **{k: truth[t][k] for k in ('phi1_prog_deg', 't_end_myr')},
                             stratum=[k for k, m in strata.items() if t in m][0]) for t in targets],
               arms={a: arm_summary(a) for a in arms},
               versus_initial={a+' minus '+base: paired(base, a) for base in arms if base.startswith('initial')
                               for a in arms if a != base},
               per_target={t: {a: [('none' if not x['answered'] else '{:+.1f}deg x{:.2f}{}'.format(
                   x['dphi'], x['ratio'], ' OK' if x['both'] else '')) for x in arms[a].get(t, [])] for a in arms} for t in targets})
json.dump(summary, open(out_path, 'w'), indent=1, ensure_ascii=False)

for a, s in summary['arms'].items():
    print('== {} | trials {} | no answer {} | timed out {} | invalid attempts {}'.format(a, s['trials'], s['no_answer'], s['timed_out'], s['invalid_attempts']))
    print('   both {}/{} | position {}/{} | time {}/{}'.format(*s['both'], *s['position'], *s['time']))
    print('   time by stratum', s['time_by_stratum'], '| both by stratum', s['both_by_stratum'])
    print('   too long {} / too short {} | median submitted/true {:.2f} | median miss factor {}'.format(
        s['too_long'], s['too_short'], s['median_submitted_over_true'], s['median_error_factor_of_misses']))
    print('   targets by repeats right: both', s['targets_by_repeats_right_both'], '| time', s['targets_by_repeats_right_time_ok'])
    if 'tokens_total' in s:
        print('   tokens total {:,} median {:,}'.format(s['tokens_total'], s['tokens_median']))
    if 'time_misses' in s:
        print('   time misses {}: never tried a time near truth {} | tried but did not choose {} (best-scoring try was right in {}) | median distinct times tried {}'.format(
            s['time_misses'], s['time_misses_never_tried_true_time'], s['time_misses_tried_but_not_chosen'],
            s['time_misses_where_best_tried_was_right'], s['median_distinct_times_tried']))
print()
for a, r in summary['versus_initial'].items():
    print('== {} over {} targets'.format(a, r['targets']))
    for k in ('both', 'time', 'position'):
        v = r[k]
        print('   {}: {:+.3f} [{:+.3f}, {:+.3f}] up {} same {} down {}'.format(k, v['diff'], v['lo'], v['hi'], v['up'], v['same'], v['down']))
print()
for t in targets:
    print(t, truth[t]['phi1_prog_deg'], truth[t]['t_end_myr'])
    for a in arms:
        print('    {:16s} {}'.format(a, ' | '.join(summary['per_target'][t][a])))

