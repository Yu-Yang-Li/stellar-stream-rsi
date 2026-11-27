"""Score a trial's submitted answer: score_answer.py <run_dir> <target>"""
import json
import sys
from pathlib import Path
import evalcore

run, target = Path(sys.argv[1]), sys.argv[2]
result = dict(target=target, status='no_answer', hard=0, soft=0.)
try:
    answer = json.loads((run/'answer.json').read_text())
    phi1, t_end = float(answer['phi1_prog_deg']), float(answer['t_end_myr'])
    result = evalcore.final_score(target, phi1, t_end)
except (IOError, ValueError, KeyError, TypeError) as exc:
    result['reason'] = '{}: {}'.format(type(exc).__name__, exc)[:200]
result.update(evalcore.ledger_summary(run/'ledger'))
(run/'result.json').write_text(json.dumps(result, indent=1))
print(json.dumps(result))

