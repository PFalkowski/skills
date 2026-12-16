"""The four edits of arm B over arm A, as exact string replacements on arm A's bytes.

An arm is four bits, one per edit in EDIT_ORDER: "0000" is arm A, "1111" is arm B. The one-edit design of two arms calls them "0" and "1" (ALIAS). build() applies the
replacements of the edits that are on to the text of arm A's commit, so every other arm is made mechanically
and checked byte for byte: "0000" must equal arm A and "1111" must equal arm B (test_harness.py and run.py).
"""
import re

EDIT_ORDER = ["e1", "e2", "e3", "e4"]
ALIAS = {"0": "0000", "1": "1111"}

SWEEP_OLD_1 = "the manager runs the sweep as one dynamic `Workflow` (orchestrating it, not doing it itself):"
SWEEP_NEW_1 = ("the manager runs the sweep as the shipped [`manager-sweep`](../workflows/manager-sweep.js) `Workflow` "
               "(orchestrating it, not doing it itself; it also resolves PR conflicts, as `kind: 'conflict'` items, and "
               "normalises each returned sha to its first 40-hex string), never a script written again by hand:")
SWEEP_OLD_2 = "and a re-review of the delta, until nothing blocks. Minor and nit findings"
SWEEP_NEW_2 = ("and a re-review of the delta, until nothing blocks. The script returns one short line per PR (number, head sha, "
               "verdict, open blocker count), never the full verdicts: they stay in the PR comments, and a long return lands "
               "in this session's context and is re-read on every later turn. Minor and nit findings")
DATE_OLD = "In a local-model session the script runs one agent at a time. These tickets"
DATE_NEW = "In a local-model session the script runs one agent at a time. Take every date from `date`, never from memory. These tickets"
ROW_OLD = "| Fresh session, unused MCPs, or workflow-heavy CLAUDE.md |"
ROW_NEW = ("| A long conductor session: many dispatched workflows or sweep rounds, or a context that is mostly their results | "
           "Write a [`handoff`](../handoff/SKILL.md) and continue in a fresh session; every later turn re-reads that context |\n"
           "| Fresh session, unused MCPs, or workflow-heavy CLAUDE.md |")

EDITS = {
    "e1": [("manager/PRINCIPAL.md", "its `RESULT`; stops at irreversible lines",
            "its compact result (the full record is at `recordPath`); stops at irreversible lines")],
    "e2": [("manager/SKILL.md", SWEEP_OLD_1, SWEEP_NEW_1), ("manager/SKILL.md", SWEEP_OLD_2, SWEEP_NEW_2)],
    "e3": [("manager/SKILL.md", DATE_OLD, DATE_NEW)],
    "e4": [("save-tokens/SKILL.md", ROW_OLD, ROW_NEW)],
}
FILES = sorted({f for parts in EDITS.values() for f, _, _ in parts})


def is_arm(name):
    return bool(re.fullmatch(r"[01]{%d}" % len(EDIT_ORDER), name))


def build(arm, read_a):
    """Text of each edited file for an arm: read_a(path) gives arm A's bytes as str; returns {path: str}."""
    out = {f: read_a(f) for f in FILES}
    for edit, bit in zip(EDIT_ORDER, arm):
        if bit == "1":
            for path, old, new in EDITS[edit]:
                if out[path].count(old) != 1:
                    raise ValueError(f"{edit}: the old text must occur once in {path}")
                out[path] = out[path].replace(old, new)
    return out
