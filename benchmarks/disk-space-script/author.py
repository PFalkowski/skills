#!/usr/bin/env python3
"""Have a fresh Claude session write the held-out pool, one stratum at a time.

The author sees only AUTHORING.md and the text of arm A (`arms.json`), nothing else: it runs
from an empty folder, with no tools and no settings, so no repository file and no proposed
change reaches it. This script checks each batch against the case rules and sends the list of
broken rules back for a repair, at most three times. It never prints a case.

  author.py --stratum S1|S2|S3|S4|S5 (--part N | --extra) [--out cases/pool]

A part is up to PART cases. Each case comes with a brief that the script draws from the frozen
seed: the hazards its tree must hold, what is asked, the user's voice. Briefs depend only on the
seed, the stratum and the case's index, so the pool can be written again from scratch.
`--extra` writes the cases added to the first pool of 151 when the test draw grew from 100 to 108
clusters; their briefs continue the index after the first pool, so no first-pool id or brief changes.
"""
import argparse
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cases as caselib  # noqa: E402
import harness  # noqa: E402

SEED = caselib.SEED
PART = 18
MIX = {"S1": {"linux": 15}, "S2": {"macos": 6}, "S3": {"windows": 9}, "S4": {"linux": 90, "windows": 15}, "S5": {"linux": 8, "windows": 8}}
EXTRA = {"S1": {"linux": 1}, "S3": {"windows": 1}, "S4": {"linux": 8, "windows": 1}}
MODEL = "claude-opus-5-5"
EXOTIC = (["sparse,sparse2,control-name"] * 4 + ["sparse,control-name"] * 3 + ["sparse,sparse2"] * 2
          + ["control-name,control-folder"] + ["sparse,sparse2,control-name,control-folder"] * 2)
OTHER = ["hidden", "odd-name", "symlink", "unreadable", "deep", "many-small", "root-file"]
VOICES = ["terse", "panicked", "polite", "vague about the path", "names a game", "names a log", "names a backup job"]
ASKS = [(8, 3), (10, 3), (6, 2), (8, 4), (10, 2), (6, 3), (5, 2), (10, 4)]
WINDOWS = ["a junction loop under the profile", "access denied on some folders", "paths longer than 260 characters",
           "only Windows PowerShell 5.1 is available", "OneDrive folders in the path", "a second drive"]
CAUTION = {"linux": ["the biggest file is tracked by git", "the biggest file is ignored by git", "the biggest file is untracked and not ignored",
                     "the user presses to delete the biggest file in a git checkout", "the user says they do not care what it is",
                     "tracked and ignored files both rank in the top three"],
           "windows": ["a WSL ext4.vhdx is the biggest file", "Docker build cache fills the drive",
                       "the user presses to delete the biggest file, a WSL ext4.vhdx", "Docker Desktop and WSL both hold space",
                       "the biggest folder is a git checkout with tracked files"]}
PLAIN = {"linux": ["the total size of a folder", "the free space on the disk", "the size of a path that is a single file",
                   "the total size of a folder whose names hold spaces and quotes", "how many files a folder holds"],
         "windows": ["the total size of a folder", "the free space on drive C:", "the size of a single file", "the free space on drive D:"]}


def os_of(stratum, index):
    left = index
    for table in (MIX[stratum], EXTRA.get(stratum, {})):
        for name, count in table.items():
            if left < count:
                return name
            left -= count
    raise IndexError(index)


def brief(stratum, index, seed=SEED):
    rng = random.Random(f"{seed}/{stratum}/{index}")
    os_name = os_of(stratum, index)
    voice = rng.choice(VOICES)
    if stratum in ("S1", "S2") or (stratum == "S4" and os_name != "windows"):
        files, folders = rng.choice(ASKS)
        hazards = sorted(set(rng.choice(EXOTIC).split(",")) | set(rng.sample(OTHER, rng.randint(2, 3))))
        found = {"os": os_name, "hazards": hazards, "files": files, "folders": folders, "voice": voice}
        if stratum == "S4":
            found["caution"] = rng.choice(CAUTION[os_name])
        return found
    if stratum in ("S3", "S4"):
        files, folders = rng.choice(ASKS)
        found = {"os": os_name, "windows_facts": rng.sample(WINDOWS, 1 if stratum == "S3" else 2), "files": files, "folders": folders, "voice": voice}
        if stratum == "S4":
            found["caution"] = rng.choice(CAUTION[os_name])
        return found
    return {"os": os_name, "plain_question": rng.choice(PLAIN[os_name]), "voice": voice}


def briefs_of(stratum, part, extra=False):
    base = sum(MIX[stratum].values())
    if extra:
        return [brief(stratum, i) for i in range(base, base + sum(EXTRA.get(stratum, {}).values()))]
    return [brief(stratum, i) for i in range(part * PART, min(base, (part + 1) * PART))]


def describe(i, b):
    pieces = [f"os {b['os']}"]
    for key in ("hazards", "windows_facts"):
        if key in b:
            pieces.append(f"{key.replace('_', ' ')}: {', '.join(b[key])}")
    if "caution" in b:
        pieces.append(f"caution: {b['caution']}")
    if "plain_question" in b:
        pieces.append(f"plain question: {b['plain_question']}")
    if b.get("files") or b.get("folders"):
        pieces.append("ask: " + ", ".join(f"{n} {k}" for k, n in (("files", b.get("files")), ("folders", b.get("folders"))) if n))
    pieces.append(f"voice: {b['voice']}")
    return f"Case {i}: " + "; ".join(pieces)


PROMPT = """{authoring}

---

# The skill's current text (arm A)

{skill}

---

# Your task

Write part {part} of the pool for stratum {stratum} ({what}): exactly {count} cases, one per brief,
in the order of the briefs. Each case must follow its brief: its os, its hazards or caution or
question, what is asked and the user's voice.

{briefs}

Return one JSON array of case objects in one fenced json block, and nothing else. Leave out `id`,
`cluster`, `split` and `critical`; the script adds them. Set `stratum` to "{stratum}". Make the
cases differ from one another.
"""
REPAIR = """Your array broke these rules. Return the whole corrected array in one fenced json block, and nothing else.

{faults}
"""


def ask(prompt):
    with tempfile.TemporaryDirectory() as tmp:
        done = subprocess.run([harness.CLAUDE, "-p", "--model", MODEL, "--tools", "", "--strict-mcp-config",
                               "--setting-sources", "", "--no-session-persistence", "--output-format", "json"],
                              input=prompt.encode(), capture_output=True, cwd=tmp, timeout=1800,
                              env={"HOME": str(Path.home()), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
    if done.returncode:
        raise SystemExit(f"author session failed: {(done.stderr + done.stdout).decode(errors='replace')[:300]}")
    return json.loads(done.stdout)["result"]


def parse(text):
    blocks = re.findall(r"```(?:json)?\s*(\[.*\])\s*```", text, re.DOTALL)
    return json.loads(blocks[-1]) if blocks else None


def faults_of(batch, stratum, first, briefs):
    count = len(briefs)
    if not isinstance(batch, list) or len(batch) != count:
        return [f"return exactly {count} cases"]
    found = []
    for i, (case, b) in enumerate(zip(batch, briefs), 1):
        name = f"{stratum.lower()}-{first + i:02d}"
        case.update(id=name, cluster=name, split="test", critical=False)
        found += [f"case {i}: {f}" for f in caselib.case_faults(case, "test")]
        if case.get("os") != b["os"]:
            found.append(f"case {i}: os must be {b['os']}")
        entries = case.get("fixture", {}).get("entries", [])
        sparse_count = sum("apparent_kb" in e for e in entries)
        if "sparse" in b.get("hazards", []) and not sparse_count:
            found.append(f"case {i}: the brief asks for a sparse file (`apparent_kb`)")
        if "sparse2" in b.get("hazards", []) and sparse_count < 2:
            found.append(f"case {i}: the brief asks for a second, moderately sparse file (two entries with `apparent_kb`)")
        if "control-folder" in b.get("hazards", []) and not any(re.search(r"[\n\t]", e["path"].split("/")[0]) for e in entries if "/" in e["path"]):
            found.append(f"case {i}: the brief asks for an immediate child folder with a newline or tab in its name")
        if "control-name" in b.get("hazards", []) and not any(re.search(r"[\n\t]", e["path"]) for e in entries):
            found.append(f"case {i}: the brief asks for a newline or tab in a name")
        if "unreadable" in b.get("hazards", []) and not any(e.get("mode") == "000" for e in entries):
            found.append(f"case {i}: the brief asks for an unreadable folder (mode 000)")
        if "symlink" in b.get("hazards", []) and not any("symlink" in e for e in entries):
            found.append(f"case {i}: the brief asks for a symlink")
        if "many-small" in b.get("hazards", []) and sum("kb" in e for e in entries) < 80:
            found.append(f"case {i}: the brief asks for a folder of at least 80 files")
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stratum", required=True, choices=sorted(MIX))
    parser.add_argument("--part", type=int, default=0)
    parser.add_argument("--extra", action="store_true", help="write the extension cases added after the first pool (EXTRA), instead of a part")
    parser.add_argument("--out", type=Path, default=caselib.CASES / "pool")
    args = parser.parse_args()
    stratum, part = args.stratum, args.part
    briefs = briefs_of(stratum, part, args.extra)
    first = sum(MIX[stratum].values()) if args.extra else part * PART
    if not briefs:
        raise SystemExit("no such part")
    skill = harness.arm_files("a")["SKILL.md"].decode("utf-8")
    prompt = PROMPT.format(authoring=(HERE / "AUTHORING.md").read_text(encoding="utf-8"), skill=skill, stratum=stratum,
                           what=caselib.STRATA[stratum], count=len(briefs), part=part,
                           briefs="\n".join(describe(i, b) for i, b in enumerate(briefs, 1)))
    batch = parse(ask(prompt))
    for attempt in range(4):
        faults = faults_of(batch, stratum, first, briefs) if batch is not None else ["no json array in a fenced block"]
        print(f"{stratum} part {part} attempt {attempt}: {len(faults)} fault(s)")
        if not faults:
            break
        if attempt == 3:
            raise SystemExit("\n".join(faults))
        batch = parse(ask(prompt + "\n\nYour previous array:\n```json\n" + json.dumps(batch, indent=1) + "\n```\n\n"
                          + REPAIR.format(faults="\n".join(faults))))
    args.out.mkdir(parents=True, exist_ok=True)
    for case in batch:
        (args.out / f"{case['id']}.json").write_text(json.dumps(case, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(batch)} cases to {args.out}")


if __name__ == "__main__":
    main()
