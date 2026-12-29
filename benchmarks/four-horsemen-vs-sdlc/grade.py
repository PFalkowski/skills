#!/usr/bin/env python3
"""Grade one finished workspace against a case's hidden tests.

The workspace's own tests/ folder is discarded, the case's visible tests are restored
from the starter, the hidden tests are copied in, and the suite runs with unittest in
a fresh temporary copy, a scrubbed environment and a timeout that kills the process
group. Pass means every visible and hidden test ran and passed, and none was skipped.

    grade.py <case-dir> <workspace-dir>        -> prints one JSON line
    grade.py --validate <case-dir>             -> starter fails hidden, reference passes x3
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

TIMEOUT = 120
IGNORE = shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".venv")


def run_suite(tree):
    env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", "HOME": str(tree)}
    proc = subprocess.Popen([sys.executable, "-I", "-m", "unittest", "discover", "-s", "tests", "-t", ".", "-v"],
                            cwd=tree, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
        return {"returncode": None, "ran": 0, "skipped": 0, "output": out[-4000:], "error": "timeout"}
    ran = re.search(r"^Ran (\d+) tests?", out, re.M)
    skipped = re.search(r"skipped=(\d+)", out)
    bad = sum(int(n) for n in re.findall(r"(?:failures|errors)=(\d+)", out))
    return {"returncode": proc.returncode, "ran": int(ran.group(1)) if ran else 0, "failed": bad,
            "skipped": int(skipped.group(1)) if skipped else 0, "output": out[-4000:]}


def count_tests(case):
    pattern = re.compile(r"^\s+def (test\w*)\(", re.M)
    files = list((case / "repo" / "tests").glob("test*.py")) + list((case / "hidden").glob("test*.py"))
    return sum(len(pattern.findall(f.read_text(encoding="utf-8"))) for f in files)


def assemble(case, source, tmp):
    tree = Path(tmp) / "tree"
    shutil.copytree(source, tree, ignore=IGNORE)
    shutil.rmtree(tree / "tests", ignore_errors=True)
    shutil.copytree(case / "repo" / "tests", tree / "tests", ignore=IGNORE)
    for f in (case / "hidden").glob("test*.py"):
        shutil.copy2(f, tree / "tests" / f.name)
    return tree


def grade(case, workspace):
    case, workspace = Path(case), Path(workspace)
    expected = count_tests(case)
    with tempfile.TemporaryDirectory() as tmp:
        result = run_suite(assemble(case, workspace, tmp))
    result["expected"] = expected
    result["fraction"] = round(max(0, result["ran"] - result.get("failed", 0)) / expected, 4) if expected else 0.0
    result["passed"] = (result["returncode"] == 0 and result["ran"] == expected and result["skipped"] == 0)
    return result


def validate(case):
    case = Path(case)
    problems = []
    starter = grade(case, case / "repo")
    if starter["passed"]:
        problems.append("starter passes the hidden tests")
    with tempfile.TemporaryDirectory() as tmp:
        ref = Path(tmp) / "ref"
        shutil.copytree(case / "repo", ref, ignore=IGNORE)
        shutil.copytree(case / "reference", ref, dirs_exist_ok=True, ignore=IGNORE)
        for i in range(3):
            r = grade(case, ref)
            if not r["passed"]:
                problems.append(f"reference run {i} fails: ran {r['ran']}/{r['expected']}\n{r['output'][-1500:]}")
                break
    for name in ("task.md", "meta.json", "repo/README.md"):
        if not (case / name).is_file():
            problems.append(f"missing {name}")
    return {"case": case.name, "ok": not problems, "expected_tests": count_tests(case),
            "starter_ran": starter["ran"], "problems": problems}


if __name__ == "__main__":
    if sys.argv[1] == "--validate":
        report = validate(sys.argv[2])
        print(json.dumps(report, indent=1))
        sys.exit(0 if report["ok"] else 1)
    print(json.dumps(grade(sys.argv[1], sys.argv[2])))
