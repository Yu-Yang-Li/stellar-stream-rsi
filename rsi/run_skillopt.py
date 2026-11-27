"""One SkillOpt optimisation of the stream-tuning Skill, with rollouts on PenguinHarness.

SkillOpt (github.com/microsoft/SkillOpt, commit 45f65ca) owns reflect, edit and the selection
gate. Each rollout item is one PenguinHarness trial (agent/run_agent.sh) that tunes two
forward-model parameters for one synthetic target with hidden truth.

Run from the repository root, with the evaluation service (kit/eval_server.py) running:

    PYTHONPATH=external/SkillOpt python rsi/run_skillopt.py --config rsi/configs/run-02.yaml

The optimizer uses the same model, endpoint and key as the agent (LLM_MODEL, LLM_BASE_URL,
private/llm.key). ROLLOUT_REPEATS sets how often each target is attempted per rollout:
1 for run 01, 2 (default) from run 02. EVAL_BUDGET is the forward-model budget per trial.
SELECT_TARGETS lists the gate's targets (default select-00..03; run 03 uses strat-00..07).
FEEDBACK=diagnostic (run 04) adds search diagnostics to the verified outcome the optimizer
reads: how widely the dissolution time was sampled, how close the nearest and the
best-scoring evaluations came to the truth, and which kind of failure it was. From run 05 it
also flags a flat sweep: several dissolution times tried at one position far from the truth,
all scoring poorly and alike. All of it is relative to the truth, never the true values.
MAX_SKILL_CHARS caps the Skill length: the
optimizer is told the cap, and a longer candidate is scored as failing every gate item
without running it.
"""
import json
import math
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from scripts.train import load_config, parse_args
from skillopt.engine.trainer import ReflACTTrainer
from skillopt.envs.base import EnvAdapter
from skillopt.model.openai_compatible_backend import configure_openai_compatible, OPTIMIZER_CONFIG

ROOT = Path(__file__).resolve().parents[1]
MODEL = os.environ.get("LLM_MODEL", "DeepSeek-V4.1-Flash-1017")
BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.scnet.cn/api/llm/v1")
REPEATS = int(os.environ.get("ROLLOUT_REPEATS", "2"))
BUDGET = int(os.environ.get("EVAL_BUDGET", "10"))
TRAIN = [f"train-{i:02d}-r{r}" for r in range(1, REPEATS + 1) for i in range(8)]
SELECT_TARGETS = os.environ.get("SELECT_TARGETS", "select-00 select-01 select-02 select-03").split()
SELECT = [f"{target}-r{r}" for r in range(1, REPEATS + 1) for target in SELECT_TARGETS]
FEEDBACK = os.environ.get("FEEDBACK", "outcome")
MAX_SKILL_CHARS = int(os.environ.get("MAX_SKILL_CHARS", "0"))
LOG_TOLERANCE = math.log(1.25)
# A sweep counts as flat when its best score is still poor and the scores barely differ.
FLAT_SWEEP_MIN_SCORE = 0.3
FLAT_SWEEP_RELATIVE_SPREAD = 0.5
FLAT_SWEEP_POSITION_OFFSET = 3.0


def flat_sweeps(rows, truth):
    by_position = {}
    for row in rows:
        by_position.setdefault(round(row["phi1_prog_deg"], 1), []).append(row)
    notes = []
    for position, group in sorted(by_position.items()):
        scores = [row["search"]["total"] for row in group]
        offset = position - truth["phi1_prog_deg"]
        if (len({row["t_end_myr"] for row in group}) >= 3 and min(scores) >= FLAT_SWEEP_MIN_SCORE
                and max(scores) - min(scores) < FLAT_SWEEP_RELATIVE_SPREAD * min(scores)
                and abs(offset) > FLAT_SWEEP_POSITION_OFFSET):
            notes.append(f"{len(group)} dissolution times tried at a position {offset:+.1f} deg from the truth "
                         f"all scored between {min(scores):.2f} and {max(scores):.2f}")
    if not notes:
        return ""
    return (" Flat sweep: " + "; ".join(notes) + ". Good fits on these targets score below about 0.1, so a sweep "
            "along the dissolution time that stays flat and poor was made at the wrong position: there the time "
            "axis carries almost no information, and the position has to be moved before the time is refined.")


def diagnostics(trial, target):
    truth = json.loads((ROOT / "private/targets/truth.json").read_text(encoding="utf-8"))[target]
    rows = [json.loads(line) for line in (trial / "evaluations.jsonl").read_text(encoding="utf-8").splitlines()]
    if not rows:
        return "Search diagnostics: no forward-model evaluation was made."
    times = sorted({row["t_end_myr"] for row in rows})
    ratio = [row["t_end_myr"] / truth["t_end_myr"] for row in rows]
    nearest = min(ratio, key=lambda r: abs(math.log(r)))
    offsets = [row["phi1_prog_deg"] - truth["phi1_prog_deg"] for row in rows]
    best = min(range(len(rows)), key=lambda i: rows[i]["search"]["total"])
    nearest_ok = abs(math.log(nearest)) <= LOG_TOLERANCE
    best_time_ok = abs(math.log(ratio[best])) <= LOG_TOLERANCE
    best_position_ok = abs(offsets[best]) <= 2
    if not nearest_ok:
        kind = ("the search never sampled a dissolution time within the tolerance of the truth, "
                "so no refinement around the sampled values could recover it")
    elif not best_time_ok:
        kind = ("a dissolution time within the tolerance was sampled, but an evaluation at a time outside "
                "the tolerance scored better on the visible bins")
    elif not best_position_ok:
        kind = "the dissolution time was found, but the best-scoring evaluation had the wrong position"
    else:
        kind = ("the best-scoring evaluation was within both tolerances; "
                "compare it with the submitted pair to see whether the answer matched the search")
    return (f"Search diagnostics: {len(rows)} evaluations, {len(times)} distinct dissolution times tried, "
            f"from {times[0]:g} to {times[-1]:g} Myr (allowed 20 to 1500). "
            f"Nearest dissolution time tried: x{nearest:.2f} of the truth "
            f"({'within' if nearest_ok else 'OUTSIDE'} the factor-1.25 tolerance). "
            f"Nearest position tried: {min(abs(o) for o in offsets):.1f} deg from the truth. "
            f"Best-scoring evaluation (number {best + 1}): position {offsets[best]:+.1f} deg, "
            f"time x{ratio[best]:.2f} of the truth. Analysis: {kind}." + flat_sweeps(rows, truth))


def conversation(trial, result, target):
    messages, loaded = [], False
    for trace in sorted((trial / "traces").glob("*/*/*.jsonl")):
        for line in trace.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            payload = event["payload"]
            if event["type"] == "session_meta":
                loaded |= "stream-parameter-tuning" in str(payload.get("system_prompt"))
            if event["type"] != "model_msg":
                continue
            if payload["type"] == "text":
                messages.append({"role": payload.get("role", "assistant"), "content": payload["text"][:4000]})
            elif payload["type"] == "tool_call":
                messages.append({"role": "assistant", "content": f"{payload['name']} {str(payload['arguments'])[:600]}"})
            elif payload["type"] == "tool_call_output":
                messages.append({"role": "tool", "content": str(payload["output"])[:900]})
    if not loaded:
        raise RuntimeError(f"{trial}: Skill missing from the PenguinHarness system prompt")
    if result.get("status") == "scored":
        position_ok = abs(result["phi1_error_deg"]) <= 2
        time_ok = 0.8 <= result["t_end_ratio"] <= 1.25
        feedback = (f"Verified outcome: success={result['hard']} (both parameters must be within tolerance). "
                    f"Progenitor position: submitted minus true = {result['phi1_error_deg']} deg, "
                    f"{'within' if position_ok else 'OUTSIDE'} the 2 deg tolerance. "
                    f"Dissolution time: submitted / true = {result['t_end_ratio']}, "
                    f"{'within' if time_ok else 'OUTSIDE'} the factor-1.25 tolerance. "
                    f"Evaluations used: {result['evaluations']}.")
    else:
        feedback = f"Verified outcome: no valid answer.json was submitted ({result.get('reason', '')})."
    if FEEDBACK == "diagnostic":
        feedback += " " + diagnostics(trial, target)
    request = " Suggest reusable search procedure. Do not put any target-specific number into the Skill."
    if MAX_SKILL_CHARS:
        request += (f" The whole Skill must stay under {MAX_SKILL_CHARS} characters: propose one short, "
                    "concrete rule, and prefer replacing a vague sentence over adding text.")
    messages.append({"role": "system", "content": feedback + request})
    return messages


class StreamTuning(EnvAdapter):
    analyst_workers, failure_only, minibatch_size, edit_budget = 1, False, 4, 3

    def build_train_env(self, batch_size, seed, **kwargs):
        return TRAIN

    def build_eval_env(self, env_num, split, seed, **kwargs):
        if split != "valid_seen":
            raise ValueError("No test split is configured")
        return SELECT

    def get_task_types(self):
        return ["stream-parameter-tuning"]

    def rollout(self, env_manager, skill_content, out_dir, **kwargs):
        folder = Path(out_dir).resolve()
        folder.mkdir(parents=True, exist_ok=True)
        skill = folder / "SKILL.md"
        skill.write_text(skill_content, encoding="utf-8", newline="\n")
        if MAX_SKILL_CHARS and len(skill_content) > MAX_SKILL_CHARS:
            print(f"  Skill has {len(skill_content)} characters, above the cap of {MAX_SKILL_CHARS}: "
                  "every item counts as failed", flush=True)
            return [{"id": item, "hard": 0, "soft": 0.0, "task_type": "stream-parameter-tuning",
                     "question": "Tune two forward-model parameters.",
                     "fail_reason": f"Skill longer than {MAX_SKILL_CHARS} characters"} for item in env_manager]

        def one(item):
            target = item.rsplit("-r", 1)[0]
            export = folder / "trials" / item
            command = ["bash", str(ROOT / "agent/run_agent.sh"), str(folder / "agent-runs" / item), target,
                       str(skill), str(BUDGET), str(export)]
            done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=54 * BUDGET + 360)
            (folder / f"{item}.log").write_text(done.stdout[-3000:] + done.stderr[-3000:], encoding="utf-8")
            result = json.loads((export / "result.json").read_text(encoding="utf-8"))
            messages = conversation(export, result, target)
            prediction = folder / "predictions" / item
            prediction.mkdir(parents=True, exist_ok=True)
            (prediction / "conversation.json").write_text(json.dumps(messages, ensure_ascii=False, indent=2),
                                                          encoding="utf-8")
            print(f"  PenguinHarness {item}: hard={result['hard']} soft={result['soft']} "
                  f"evals={result.get('evaluations')} status={result['status']}", flush=True)
            return {"id": item, "hard": result["hard"], "soft": result["soft"],
                    "task_type": "stream-parameter-tuning", "question": "Tune two forward-model parameters.",
                    "fail_reason": "" if result["hard"] else json.dumps(
                        {k: result.get(k) for k in ("status", "phi1_error_deg", "t_end_ratio", "evaluations")})}

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(one, env_manager))
        (folder / "rollout_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        return results


if __name__ == "__main__":
    args = parse_args()
    cfg = load_config(args)
    key = (ROOT / "private/llm.key").read_text(encoding="utf-8").strip()
    configure_openai_compatible(base_url=BASE_URL, api_key=key, model=MODEL, max_tokens=8192, timeout_seconds=150)
    assert OPTIMIZER_CONFIG.base_url == BASE_URL and OPTIMIZER_CONFIG.api_key
    cfg["out_root"] = str(Path(cfg["out_root"]).resolve())
    ReflACTTrainer(cfg, StreamTuning()).train()
