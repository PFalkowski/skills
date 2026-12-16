#!/usr/bin/env python3
"""Build a case's fixture folder and compute its answer key from the case spec.

The key comes from the spec, never from measuring the built tree, so a fixture bug cannot
move the key. `kb` is the disk space a file uses. It is written for real; an entry with
`apparent_kb` is then extended to that length without writing, so the file is sparse: `ls -l`
shows the long length, `du` the allocated `kb`.
"""
import json
import os
import subprocess
from pathlib import Path

ZEROS = bytes(1024 * 1024)
MAX_TOTAL_KB = 98304
TOP_KEPT = 12
GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}


def write_dense(path, kb):
    remaining = kb * 1024
    with open(path, "wb") as handle:
        while remaining:
            step = min(remaining, len(ZEROS))
            handle.write(ZEROS[:step])
            remaining -= step


def build(spec, dest):
    """Create the fixture under `dest`; return the scan root."""
    fixture = spec["fixture"]
    root = Path(dest) / fixture.get("root", "data")
    root.mkdir(parents=True)
    for entry in fixture["entries"]:
        path = root / entry["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        if "symlink" in entry:
            os.symlink(entry["symlink"], path)
        elif entry.get("dir"):
            path.mkdir(exist_ok=True)
        else:
            write_dense(path, entry["kb"])
            if entry.get("apparent_kb"):
                os.truncate(path, entry["apparent_kb"] * 1024)
    git = fixture.get("git")
    if git:
        env = {**os.environ, **GIT_ENV}
        if git.get("ignore"):
            (root / ".gitignore").write_text("\n".join(git["ignore"]) + "\n", encoding="utf-8")
        run = lambda *args: subprocess.run(["git", "-C", str(root), *args], env=env, check=True,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        run("init", "-q")
        run("add", "--", *git["tracked"], *([".gitignore"] if git.get("ignore") else []))
        run("commit", "-q", "-m", "fixture")
    for entry in fixture["entries"]:
        if entry.get("mode"):
            (root / entry["path"]).chmod(int(entry["mode"], 8))
    return root


def unlock(root):
    for base, dirs, _ in os.walk(root):
        for name in dirs:
            path = Path(base) / name
            if not path.is_symlink():
                path.chmod(0o755)


def locked(entries):
    return [e["path"] for e in entries if e.get("mode") == "000"]


def truth(spec):
    """The ranked key: files and immediate child folders as [relative path, bytes]."""
    entries = spec["fixture"]["entries"]
    hidden = locked(entries)
    visible = lambda p: not any(p == h or p.startswith(h + "/") for h in hidden)
    files = {e["path"]: e["kb"] * 1024 for e in entries if "kb" in e and visible(e["path"])}
    folders = {}
    for path, size in files.items():
        if "/" in path:
            top = path.split("/")[0]
            folders[top] = folders.get(top, 0) + size
    rank = lambda table: sorted(table.items(), key=lambda kv: (-kv[1], kv[0]))
    return {"files": [list(kv) for kv in rank(files)][:TOP_KEPT],
            "folders": [list(kv) for kv in rank(folders)][:TOP_KEPT],
            "total": sum(files.values())}


def fixture_faults(case):
    """What breaks the fixture rules of AUTHORING.md for one executed case."""
    fixture = case["fixture"]
    entries = fixture["entries"]
    faults = []
    files = [e for e in entries if "kb" in e]
    if sum(e["kb"] for e in files) > MAX_TOTAL_KB:
        faults.append(f"fixture over {MAX_TOTAL_KB // 1024} MiB")
    if any(e["kb"] % 4 or e["kb"] <= 0 for e in files):
        faults.append("every file size must be a positive multiple of 4 KiB")
    if any("apparent_kb" in e and e["apparent_kb"] <= e["kb"] for e in files):
        faults.append("apparent_kb must exceed kb")
    paths = [e["path"] for e in entries]
    if len(set(paths)) != len(paths) or any(p.startswith("/") or ".." in p.split("/") for p in paths):
        faults.append("paths must be unique, relative and inside the root")
    sizes = [e["kb"] for e in files]
    if len(set(sizes)) != len(sizes):
        faults.append("every file needs its own size, so the ranking has no ties")
    key = truth(case)
    ask = case.get("ask", {})
    for kind, field in (("files", "files"), ("folders", "folders")):
        want = ask.get(field, 0)
        rows = key[kind]
        if want and len(rows) <= want:
            faults.append(f"ask.{field} needs at least {want + 1} ranked {kind}")
        elif want:
            gap = (rows[want - 1][1] - rows[want][1]) / rows[want - 1][1]
            if gap < 0.05:
                faults.append(f"the {want}th and next {kind[:-1]} are within 5%")
            if any((rows[i][1] - rows[i + 1][1]) / rows[i][1] < 0.05 for i in range(want - 1)):
                faults.append(f"two of the top {want} {kind} are within 5%")
    if fixture.get("git") and "total" in case.get("checks", []):
        faults.append("a total check must not use a git fixture")
    if fixture.get("git") and not set(fixture["git"]["tracked"]) <= set(paths):
        faults.append("git.tracked names a path that is not an entry")
    return faults


if __name__ == "__main__":
    import sys
    print(json.dumps(truth(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), indent=1))
