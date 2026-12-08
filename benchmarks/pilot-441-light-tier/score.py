#!/usr/bin/env python3
"""Score a run by benchmark-skill's decision rules (METHOD.md, § Verdict precedence).

Grades every cell with grade.py, builds the paired matrix per model, and applies the ten
steps. The interval is benchmark-skill's `paired_interval`. A cluster here is one case; it passes
for an arm when every trial passes. Run with --pilot to calibrate on development cases (control and
arm A only), and with --self-test to check the decision code on synthetic matrices.
"""
import argparse
import importlib.util
import json
import statistics
import sys
from pathlib import Path

import cases as cases_mod
import grade as grade_mod
import prompt as prompt_mod
import run as run_mod

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
_spec = importlib.util.spec_from_file_location("benchmark_skill_score", REPO / "benchmark-skill" / "scripts" / "score.py")
_method = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_method)
paired_interval = _method.paired_interval


def decide(a, b, control, critical, plan, ctx):
    """The ten steps. a, b, control: {cluster: bool} on the test split; critical: {case: (a_all, b_all)}.

    Returns (verdict, reason). Steps 1 and 3 are applied by the caller's validity and attestation checks.
    """
    margin, alpha = plan["margin"], plan["alpha"]
    n = len(a)
    wins = sum(1 for c in a if b[c] and not a[c])
    losses = sum(1 for c in a if a[c] and not b[c])
    lo, hi = paired_interval(wins, losses, n, alpha)
    a_rate = sum(a.values()) / n
    b_rate = sum(b.values()) / n
    ceiling = min(plan["ceiling_rate"], 1 - margin)
    for case, (a_all, b_all) in critical.items():
        if a_all and not b_all:
            return "REGRESSION", f"critical case {case} passed by A fails in B"
    if n < plan["min_test_clusters"]:
        return "INCONCLUSIVE", f"{n} clusters, fewer than the {plan['min_test_clusters']} frozen"
    if hi < -margin:
        return "REGRESSION", "interval entirely below -margin"
    last = ctx.get("last_allowed_suite", True)
    if a_rate <= margin or not (any(a.values()) or any(b.values()) or any(control.values())):
        return "INCONCLUSIVE", "floor effect" if last else "floor effect: run the next rung"
    ceiling_hit = a_rate >= ceiling
    if ceiling_hit and not last:
        return "INCONCLUSIVE", "ceiling: run the next rung"
    if any(effect < -margin for effect in ctx.get("earlier_suite_effects", [])):
        return "INCONCLUSIVE", "earlier loss"
    sens_w = sum(1 for c in a if a[c] and not control.get(c, False))
    sens_l = sum(1 for c in a if control.get(c, False) and not a[c])
    if (sens_w - sens_l) / n <= margin:
        return "INCONCLUSIVE", "skill not visible"
    floor_ok = b_rate >= plan["quality_floor"]
    critical_ok = all(b_all for _, b_all in critical.values())
    if lo > margin and floor_ok and critical_ok and a_rate < 1 - margin:
        return "IMPROVEMENT", ""
    if lo >= -margin and hi <= margin and floor_ok and critical_ok:
        return "NO_MEANINGFUL_CHANGE", ""
    return "INCONCLUSIVE", "ceiling" if ceiling_hit else "interval straddles the margin or the floor is not met"


def load_cells(state, run):
    run_dir = state / "runs" / run
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    cells = {}
    for path in sorted((run_dir / "cells").glob("*/*/*.json")):
        rec = json.loads(path.read_text(encoding="utf-8"))
        key = (rec["split"], rec["model"], rec["case"], rec["arm"], rec["trial"])
        if key in cells:
            raise ValueError(f"duplicate cell {key}")
        cells[key] = rec
    return manifest, cells


def validity(manifest, case_list, cells, systems):
    """Reasons the run is INVALID (step 1), as a list."""
    reasons = []
    expected = set()
    for case in case_list:
        for model in manifest["models"]:
            for arm in manifest["arms_run"]:
                for t in range(manifest["trials"]):
                    expected.add((case["split"], model, case["id"], arm, t))
    for key in sorted(expected - set(cells)):
        reasons.append(f"missing cell {key}")
    for key in sorted(set(cells) - expected):
        reasons.append(f"unexpected cell {key}")
    users = {c["id"]: prompt_mod.user_prompt(c) for c in case_list}
    for key, rec in cells.items():
        if key not in expected:
            continue
        resp = rec.get("response")
        if rec.get("returncode") != 0 or not isinstance(resp, dict):
            reasons.append(f"{key}: infrastructure error {rec.get('error') or rec.get('stderr', '')[:120]}")
            continue
        if resp.get("is_error") or resp.get("stop_reason") != "end_turn" or resp.get("terminal_reason") not in (None, "completed"):
            reasons.append(f"{key}: stopped for {resp.get('stop_reason')}/{resp.get('terminal_reason')}")
        if not str(resp.get("result", "")).strip():
            reasons.append(f"{key}: empty output")
        want = run_mod.sha(systems[key[3]] + "\n\x00\n" + users[key[2]])
        if rec["request_hash"] != want:
            reasons.append(f"{key}: request drifted from the frozen prompt")
    return reasons


def grade_cells(case_list, cells):
    by_id = {c["id"]: c for c in case_list}
    graded = {}
    for key, rec in cells.items():
        case = by_id.get(key[2])
        if case is None:
            continue
        text = (rec.get("response") or {}).get("result", "")
        report = grade_mod.parse(text)
        g = grade_mod.grade(case["key"], report)
        g["saving"] = grade_mod.saving_fields(report)
        usage = (rec.get("response") or {}).get("usage", {})
        g["tokens_out"] = usage.get("output_tokens")
        g["cost_usd"] = (rec.get("response") or {}).get("total_cost_usd")
        graded[key] = g
    return graded


def cluster_pass(graded, split, model, case_id, arm, trials):
    return all(graded[(split, model, case_id, arm, t)]["passed"] for t in range(trials))


def summarize(case_list, graded, manifest, model, arms):
    trials = manifest["trials"]
    out = {}
    for split in ("test", "gate", "dev"):
        rows = [c for c in case_list if c["split"] == split]
        if not rows:
            continue
        table = {c["id"]: {arm: cluster_pass(graded, split, model, c["id"], arm, trials) for arm in arms} for c in rows}
        out[split] = table
    return out


def saving_report(case_list, graded, manifest, model, arms):
    trials = manifest["trials"]
    result = {}
    light = [c for c in case_list if c["split"] == "test" and c["kind"] == "L"]
    for arm in arms:
        rounds, claims, size_ok, quality_ok, n = [], [], 0, 0, 0
        for c in light:
            for t in range(trials):
                g = graded[("test", model, c["id"], arm, t)]
                n += 1
                size_ok += g.get("size", False) is True
                quality_ok += g.get("quality", False) is True
                if g["saving"]["rounds"] is not None:
                    rounds.append(g["saving"]["rounds"])
                if g["saving"]["claims"] is not None:
                    claims.append(g["saving"]["claims"])
        result[arm] = {"trials": n, "size_ok": size_ok, "quality_ok": quality_ok,
                       "mean_rounds_ceiling": round(statistics.mean(rounds), 2) if rounds else None,
                       "mean_claims_ceiling": round(statistics.mean(claims), 2) if claims else None,
                       "claims_stated": len(claims)}
    if "a" in result and "b" in result and result["a"]["mean_rounds_ceiling"] and result["b"]["mean_rounds_ceiling"] is not None:
        ra, rb = result["a"]["mean_rounds_ceiling"], result["b"]["mean_rounds_ceiling"]
        result["rounds_saving"] = round(1 - rb / ra, 3)
        ca, cb = result["a"]["mean_claims_ceiling"], result["b"]["mean_claims_ceiling"]
        result["claims_saving"] = round(1 - cb / ca, 3) if ca and cb is not None else None
    return result


def report(args):
    manifest, cells = load_cells(args.state, args.run)
    plan = manifest["plan"]
    case_list = [c for s in manifest["splits"].split(",") for c in cases_mod.load(s)]
    if args.pilot:
        only = {k[2] for k in cells}
        case_list = [c for c in case_list if c["id"] in only]
    arms = manifest["arms_run"]
    systems = {arm: prompt_mod.system_prompt(run_mod.arm_files(args.state, arm)) for arm in arms}
    reasons = validity(manifest, case_list, cells, systems)
    graded = grade_cells(case_list, cells) if not reasons else {}
    out = {"run": args.run, "invalid": reasons[:20], "verdicts": {}}
    if reasons:
        out["verdict"] = "INVALID"
        return out
    ctx = json.loads(args.context.read_text(encoding="utf-8")) if args.context else {}
    for model in manifest["models"]:
        tables = summarize(case_list, graded, manifest, model, arms)
        entry = {"tables": tables}
        if args.pilot:
            entry["rates"] = {split: {arm: round(sum(r[arm] for r in t.values()) / len(t), 3) for arm in arms}
                              for split, t in tables.items()}
            entry["components"] = {
                c["id"]: {arm: [{k: v for k, v in graded[(c["split"], model, c["id"], arm, t)].items()
                                 if k not in ("saving", "tokens_out", "cost_usd")} for t in range(manifest["trials"])]
                          for arm in arms} for c in case_list}
        else:
            test = {c: v for c, v in ((cid, r) for cid, r in tables["test"].items())}
            a = {c: r["a"] for c, r in test.items()}
            b = {c: r["b"] for c, r in test.items()}
            control = {c: r["control"] for c, r in test.items()}
            critical = {}
            for c in case_list:
                if c["critical"]:
                    t = tables[c["split"]][c["id"]]
                    critical[c["id"]] = (t["a"], t["b"])
            verdict, reason = decide(a, b, control, critical, plan, ctx)
            wins = sum(1 for c in a if b[c] and not a[c])
            losses = sum(1 for c in a if a[c] and not b[c])
            lo, hi = paired_interval(wins, losses, len(a), plan["alpha"])
            entry.update(verdict=verdict, reason=reason, clusters=len(a), wins=wins, losses=losses,
                         interval=[round(lo, 3), round(hi, 3)],
                         rates={"a": sum(a.values()) / len(a), "b": sum(b.values()) / len(b),
                                "control": sum(control.values()) / len(control)},
                         all_arms_passed=sorted(c for c in a if a[c] and b[c] and control[c]),
                         all_arms_failed=sorted(c for c in a if not a[c] and not b[c] and not control[c]),
                         only_a=sorted(c for c in a if a[c] and not b[c]), only_b=sorted(c for c in a if b[c] and not a[c]),
                         unstable_clusters={arm: sum(1 for c in case_list if c["split"] == "test" and len(
                             {graded[("test", model, c["id"], arm, t)]["passed"] for t in range(manifest["trials"])}) > 1)
                             for arm in arms},
                         critical_cases=len(critical), saving=saving_report(case_list, graded, manifest, model, arms),
                         tokens_out={arm: sum(g["tokens_out"] or 0 for k, g in graded.items() if k[1] == model and k[3] == arm)
                                     for arm in arms},
                         cost_usd={arm: round(sum(g["cost_usd"] or 0 for k, g in graded.items() if k[1] == model and k[3] == arm), 2)
                                   for arm in arms})
        out["verdicts"][model] = entry
    return out


def self_test():
    plan = {"margin": 0.10, "alpha": 0.05, "min_test_clusters": 44, "quality_floor": 0.60, "ceiling_rate": 0.90}
    n = 44

    def mk(a_pass, b_pass, c_pass):
        ids = [f"c{i:02d}" for i in range(n)]
        return ({i: k < a_pass for k, i in enumerate(ids)}, b_pass, {i: k < c_pass for k, i in enumerate(ids)})
    ids = [f"c{i:02d}" for i in range(n)]
    failures = 0

    def expect(name, got, want):
        nonlocal failures
        if got[0] != want:
            failures += 1
            print("FAIL", name, got, "wanted", want)
    base_a = {i: k < 20 for k, i in enumerate(ids)}
    gain_b = {i: k < 40 for k, i in enumerate(ids)}
    control = {i: k < 8 for k, i in enumerate(ids)}
    expect("gain of 18 with no loss is an improvement", decide(base_a, gain_b, control, {}, plan, {}), "IMPROVEMENT")
    same_b = dict(base_a)
    expect("no change is not a gain", decide(base_a, same_b, control, {}, plan, {}), "INCONCLUSIVE")
    low_b = {i: k < 3 for k, i in enumerate(ids)}
    expect("a loss of 15 is a regression", decide(base_a, low_b, control, {}, plan, {}), "REGRESSION")
    expect("a lost critical case is a regression", decide(base_a, gain_b, control, {"g01": (True, False)}, plan, {}), "REGRESSION")
    expect("a failed critical case that A also failed does not regress", decide(base_a, gain_b, control, {"g01": (False, False)}, plan, {}), "INCONCLUSIVE")
    expect("fewer clusters is inconclusive", decide({i: True for i in ids[:30]}, {i: True for i in ids[:30]}, {i: False for i in ids[:30]}, {}, plan, {}), "INCONCLUSIVE")
    ceil_a = {i: k < 40 for k, i in enumerate(ids)}
    expect("ceiling on a non-final suite goes up the ladder", decide(ceil_a, ceil_a, control, {}, plan, {"last_allowed_suite": False}), "INCONCLUSIVE")
    expect("control as good as A: skill not visible", decide(base_a, gain_b, base_a, {}, plan, {}), "INCONCLUSIVE")
    expect("earlier loss blocks", decide(base_a, gain_b, control, {}, plan, {"earlier_suite_effects": [-0.2]}), "INCONCLUSIVE")
    tie = {i: k < 30 for k, i in enumerate(ids)}
    weak = {i: k < 10 for k, i in enumerate(ids)}
    expect("an exact tie on 44 clusters fits inside the margin", decide(tie, dict(tie), weak, {}, plan, {}), "NO_MEANINGFUL_CHANGE")
    one_loss = dict(tie)
    one_loss["c00"] = False
    expect("one lost cluster in a tie is inconclusive", decide(tie, one_loss, weak, {}, plan, {}), "INCONCLUSIVE")
    print("score self-test:", "FAIL" if failures else "ok")
    return failures


def main():
    if "--self-test" in sys.argv:
        sys.exit(1 if self_test() else 0)
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True, type=Path)
    ap.add_argument("--run", required=True)
    ap.add_argument("--context", type=Path, help="json: last_allowed_suite, earlier_suite_effects")
    ap.add_argument("--pilot", action="store_true")
    args = ap.parse_args()
    print(json.dumps(report(args), indent=1))


if __name__ == "__main__":
    main()
