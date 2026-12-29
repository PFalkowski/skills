#!/usr/bin/env python3
"""Closes the calibration and declares the scored runs of the dream versions. It is the declare.py of palace-versions, with the same
arguments, over this folder's adapter and plan; only the arms and the money in flight, which counts the dream sessions, differ."""
import importlib.util
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import adapter  # noqa: E402

sys.path.insert(0, str(HERE.parent))
import bench  # noqa: E402

_spec = importlib.util.spec_from_file_location("value_bench_shared_declare", HERE.parent / "palace-versions" / "declare.py")
shared = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(shared)
_run_entry = shared.run_entry


def run_entry(plan, model, name, arms, workloads, direct):
    arms = [{"palace-a": "lessons-a", "palace-b": "lessons-b"}.get(a, a) for a in arms]
    entry = _run_entry(plan, model, name, arms, workloads, direct)
    hold = entry["session_cap_usd"] + entry["session_headroom_usd"]
    return {**entry, "max_in_flight_usd": math.ceil(bench.in_flight_usd(adapter, workloads, arms, entry["workers"], hold, scored=True))}


shared.HERE, shared.run_entry = HERE, run_entry

if __name__ == "__main__":
    sys.exit(shared.main())
