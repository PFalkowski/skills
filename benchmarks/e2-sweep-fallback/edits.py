"""Arm B as an exact replacement of the sentence group e2 in arm A's manager/SKILL.md.

e2 is the paragraph of manager/SKILL.md that starts with "**Sweep small open items.**" (§ Maintenance). Arm B is arm A
with that one paragraph replaced by the text of arm-b-e2.md, so the arms differ in nothing else. While arm-b-e2.md is the
placeholder, build("b", ...) raises Placeholder.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["manager/SKILL.md"]
E2_START = "**Sweep small open items.**"
B_FILE = HERE / "arm-b-e2.md"


class Placeholder(Exception):
    pass


def paragraph_span(text):
    """(start, end) of the e2 paragraph of arm A's manager/SKILL.md: from its marker to the end of that line."""
    if text.count(E2_START) != 1:
        raise ValueError(f"manager/SKILL.md must hold {E2_START!r} exactly once, found {text.count(E2_START)}")
    start = text.index(E2_START)
    if start and text[start - 1] != "\n":
        raise ValueError("the e2 paragraph must start a line")
    end = text.find("\n", start)
    return start, len(text) if end < 0 else end


def e2_text(text):
    start, end = paragraph_span(text)
    return text[start:end]


def b_paragraph(path=B_FILE):
    body = Path(path).read_text(encoding="utf-8").rstrip("\n")
    if not body or body.startswith("PLACEHOLDER") or not body.startswith(E2_START) or "\n" in body:
        raise Placeholder(f"{path} is not a finished e2 paragraph: one line that starts with {E2_START!r}")
    return body


def build(arm, read_a, b_path=B_FILE):
    """The files of one arm as {path: text}; read_a(path) gives arm A's bytes as text."""
    if arm not in ("a", "b"):
        raise ValueError(f"no skill text for arm {arm!r}")
    built = {f: read_a(f) for f in FILES}
    if arm == "b":
        text = built["manager/SKILL.md"]
        start, end = paragraph_span(text)
        built["manager/SKILL.md"] = text[:start] + b_paragraph(b_path) + text[end:]
    return built
