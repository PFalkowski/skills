#!/usr/bin/env python3
"""Write each case's answer key to keys/<split>/<id>.json and a SHA-256 manifest of every frozen file; or check them.

Run: python3 freeze.py            (write keys and MANIFEST.sha256)
     python3 freeze.py --check    (exit 1 when any frozen file or key differs from the manifest)
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixturegen  # noqa: E402

FROZEN = ["arms.json", "decision.json", "AUTHORING.md", "PLAN.md", "fixturegen.py", "grade.py", "harness.py", "score.py",
          "selftest.py", "selftest_score.py", "selftest_fence.py", "validate_cases.py", "verify_isolation.py", "freeze.py", "fakebin/gh", "fakebin/date",
          "README.md", "plan.json", "plan-output.json", "efficient_run.py", "selftest_efficient.py", "claude_model.sh",
          "pinned_efficient.py", "pinned_score.py", "simulate_opus.py"]


def key_text(spec):
    return json.dumps(fixturegen.build(spec)["key"], indent=1, sort_keys=True) + "\n"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(check):
    lines = {}
    for split in ("dev", "test", "gate"):
        for case in sorted((HERE / "cases" / split).glob("*.json")):
            target = HERE / "keys" / split / case.name
            text = key_text(json.loads(case.read_text(encoding="utf-8")))
            if check:
                if not target.exists() or target.read_text(encoding="utf-8") != text:
                    print("key differs", split, case.name)
                    lines["!"] = True
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
            lines[f"cases/{split}/{case.name}"] = digest(case)
            lines[f"keys/{split}/{case.name}"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    for name in FROZEN:
        if (HERE / name).exists():
            lines[name] = digest(HERE / name)
    failed = lines.pop("!", False)
    manifest = "".join(f"{value}  {name}\n" for name, value in sorted(lines.items()))
    path = HERE / "MANIFEST.sha256"
    if check:
        if path.read_text(encoding="utf-8") != manifest:
            old = dict(reversed(l.split("  ", 1)) for l in path.read_text(encoding="utf-8").splitlines())
            for name, value in sorted(lines.items()):
                if old.get(name) != value:
                    print("differs", name)
            failed = True
        print("FROZEN FILES DIFFER" if failed else "frozen files match the manifest")
        return 1 if failed else 0
    path.write_text(manifest, encoding="utf-8")
    print(f"{len(lines)} files in the manifest")
    return 0


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv))
