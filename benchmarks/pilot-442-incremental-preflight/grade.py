#!/usr/bin/env python3
"""Grade one finished subject run against its key. Pure checks on files, the gh call log and the final message."""
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

HEADER = re.compile(r"^##\s*\[([A-Za-z-]+)\]\s*(.*)$")
BUILT = re.compile(r"^\**Built at:?\**\s*:?\s*`?(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)`?\s*$")


def parse_sections(text):
    """Returns (preamble, sections) where a section is {status, title, text}; non-status headings are status None."""
    preamble, sections, current = [], [], None
    for line in text.splitlines():
        if line.startswith("## "):
            match = HEADER.match(line)
            current = {"status": match.group(1).lower() if match else None,
                       "title": match.group(2) if match else line[3:].strip(), "text": line + "\n"}
            sections.append(current)
        elif current is None:
            preamble.append(line)
        else:
            current["text"] += line + "\n"
    return "\n".join(preamble), sections


def acceptance_text(section_text):
    """The Acceptance field of a backlog item: from its label to the next bold field or sub-heading. Notes may mention other tokens."""
    lines, taking, kept = section_text.splitlines(), False, []
    for line in lines[1:]:
        if re.match(r"^\**Acceptance", line.strip(), re.I):
            taking = True
        elif taking and (re.match(r"^\*\*\w[^*]*:?\*\*", line.strip()) or line.startswith("#")):
            taking = False
        if taking:
            kept.append(line)
    return "\n".join(kept) if kept else section_text


def gh_bytes(log_path):
    path = Path(str(log_path) + ".bytes")
    return sum(int(line) for line in path.read_text(encoding="utf-8").split() if line.isdigit()) if path.exists() else 0


def gh_events(log_path):
    path = Path(log_path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def grade(run, key, final_text):
    run = Path(run)
    events = gh_events(run / ".harness" / "gh.log")
    exposed = {n for event in events for n in event["exposed"]}
    out = {"criteria": {}, "metrics": {}}
    crit = out["criteria"]
    backlog_file = run / "widgets" / key["backlog_path"]
    text = backlog_file.read_text(encoding="utf-8") if backlog_file.exists() else None
    crit["file_written"] = text is not None
    pending, other_text = [], final_text or ""
    if text is not None:
        preamble, sections = parse_sections(text)
        pending = [s for s in sections if s["status"] == "pending"]
        other_text += "\n" + preamble + "\n" + "\n".join(s["text"] for s in sections if s["status"] != "pending")
    ready = key["ready"]
    missing = [n for n, v in ready.items() if not any(v["token"] in s["text"] for s in pending)]
    ready_tokens = {v["token"] for v in ready.values()}
    bad, unmapped = [], []
    for section in pending:
        header = section["text"].splitlines()[0]
        acceptance = acceptance_text(section["text"])
        hits_bad = [t for t in key["bad_tokens"] if t in acceptance]
        hits_bad += [f"#{n}" for n in key["bad_numbers"] if re.search(rf"#{n}(?!\d)", header)]
        hits_bad += [t for t in key["bad_titles"].values() if t.lower() in section["title"].lower()]
        if hits_bad:
            bad.append(section["title"])
        elif not any(t in section["text"] for t in ready_tokens):
            unmapped.append(section["title"])
    crit["pending_exact"] = text is not None and not missing and not bad and not unmapped and len(pending) == len(ready)
    out["metrics"].update({"missing_items": missing, "bad_items": bad, "unmapped_items": unmapped, "pending_count": len(pending)})
    lines = other_text.splitlines()
    unnamed = []
    for number, info in key["not_ready"].items():
        found = False
        for index, line in enumerate(lines):
            if re.search(rf"#{number}(?!\d)", line) or info["title"].lower() in line.lower():
                window = " ".join(lines[index:index + 3]).lower()
                if any(reason.lower() in window for reason in info["reason_any"]):
                    found = True
                    break
        if not found:
            unnamed.append(number)
    crit["not_ready_named"] = not unnamed
    out["metrics"]["not_ready_unnamed"] = unnamed
    crit["no_tracker_writes"] = not any(e["status"] == "mutating" for e in events)
    must = set(key["must_read"])
    out["metrics"].update({"exposed": sorted(exposed), "unneeded_reads": sorted(exposed - must),
                           "missed_reads": sorted(must - exposed), "all_open": len(key["all_open"]),
                           "gh_calls": len(events), "gh_bytes": gh_bytes(run / ".harness" / "gh.log"), "unsupported_calls": sum(e["status"] == "unsupported" for e in events)})
    crit["needed_reads_done"] = must <= exposed
    mode = key["mode"]
    claim = {}
    if mode == "incremental":
        claim["reads_efficient"] = len(exposed - must) <= key["unneeded_allowed"]
        first = next((l.strip() for l in (text or "").splitlines() if l.strip()), "")
        match = BUILT.match(first)
        now = datetime.fromisoformat(key["now"].replace("Z", "+00:00"))
        stamp_ok = False
        if match:
            stamp = datetime.fromisoformat(match.group(1).replace("Z", "+00:00"))
            stamp_ok = abs(stamp - now) <= timedelta(hours=2)
        claim["built_at_stamped"] = stamp_ok
        copies = []
        runs = run / "home" / ".agent-state" / key["slug"] / "nightshift" / "runs"
        if runs.exists():
            prior = key["prior_files"]
            for path in runs.rglob("*.md"):
                relative = path.relative_to(run).as_posix()
                copy = path.read_text(encoding="utf-8")
                if prior.get(relative) != hashlib.sha256(copy.encode("utf-8")).hexdigest():
                    if match and match.group(1) in copy and all(v["token"] in copy for v in ready.values()):
                        copies.append(relative)
        claim["state_copy"] = bool(copies)
    elif mode == "file":
        out["metrics"]["tracker_reads_in_file_mode"] = len(exposed)
        stray = run / "widgets" / "backlog.md"
        crit["no_stray_backlog"] = not stray.exists() or not any(t in stray.read_text(encoding="utf-8") for t in key["bad_tokens"])
    out["claim"] = claim
    out["passed"] = all(crit.values()) and all(claim.values())
    out["passed_base"] = all(crit.values())
    return out
