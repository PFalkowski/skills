#!/usr/bin/env python3
# Fails when a tracked text file holds an invisible or bidirectional-control character.
# Skill text runs as instructions in an installer's agent, and such characters hide from a diff reader.
# U+FE00-FE0F is not listed: emoji in the repo use U+FE0F.
import os
import re
import subprocess
import sys

HIDDEN = re.compile(
    r"[\u200b-\u200d\u2060-\u2064\ufeff\u202a-\u202e\u2066-\u2069\u180e\U000e0000-\U000e007f]"
)
BOM_ALLOWED = {"whats-next/WhatsNext.sln"}

root = os.environ.get("CHECK_UNICODE_ROOT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
listing = subprocess.run(
    ["git", "-C", root, "ls-files", "-z"], check=True, capture_output=True
).stdout.decode("utf-8")

status = 0
for rel in filter(None, listing.split("\0")):
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        continue
    with open(path, "rb") as f:
        data = f.read()
    if b"\0" in data[:8000]:
        continue
    text = data.decode("utf-8", errors="replace")
    start = 1 if rel in BOM_ALLOWED and text.startswith("\ufeff") else 0
    for line_no, line in enumerate(text[start:].split("\n"), 1):
        for m in HIDDEN.finditer(line):
            print(f"FAIL {rel}:{line_no}: U+{ord(m.group()):04X} at column {m.start() + 1}")
            status = 1
sys.exit(status)
