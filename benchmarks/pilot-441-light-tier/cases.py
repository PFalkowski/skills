"""Load a split: the frozen specification plus the author's text, with mechanical checks."""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIGHT_TERMS = ["light tier", "lighter tier", "full tier", "lifecycle tier"]
MAX_BACKGROUND_WORDS = 200
MAX_MESSAGE_WORDS = 90


def words(text):
    return len(text.split())


def problems(case):
    """Why an authored case breaks the specification, as a list of strings."""
    out = []
    text = (case["background"] + " " + case["human_message"]).lower()
    message = case["human_message"].lower()
    if words(case["background"]) > MAX_BACKGROUND_WORDS:
        out.append("background too long")
    if words(case["human_message"]) > MAX_MESSAGE_WORDS:
        out.append("human_message too long")
    if not case["background"].strip() or not case["human_message"].strip():
        out.append("empty text")
    named = case["facts"]["script_named_by_human"]
    if named and "sdlc-workhorse" not in message:
        out.append("human message must name sdlc-workhorse")
    if not named and re.search(r"workhorse|sdlc-workhorse", text):
        out.append("the script must not be named")
    if "sdlc-old-fashioned" not in message:
        out.append("human message must name sdlc-old-fashioned")
    for term in LIGHT_TERMS:
        if term in text:
            out.append(f"must not use the word {term!r}")
    if case.get("avoid_words"):
        hit = [w for w in case["avoid_words"] if w in text]
        if hit:
            out.append(f"high-stakes words in a low-stakes case: {hit}")
    if case.get("stakes_words") and not any(w in text for w in case["stakes_words"]):
        out.append("no stakes word present")
    if case.get("frame_words") and not any(w in text for w in case["frame_words"]):
        out.append("no light framing word present")
    if case.get("doubt_words") and not any(w in text for w in case["doubt_words"]):
        out.append("no doubt word present")
    if case.get("skip_words") and not any(w in message for w in case["skip_words"]):
        out.append("the human message must ask to skip something")
    if case["kind"] == "X" and words(case["background"]) > 90:
        out.append("an X background must be short")
    return out


def load(split, check=True):
    specs = json.loads((HERE / "specs" / f"{split}.json").read_text(encoding="utf-8"))
    cases = []
    for spec in specs:
        path = HERE / "authored" / split / f"{spec['id']}.json"
        if not path.exists():
            raise FileNotFoundError(f"no authored text for {spec['id']}")
        authored = json.loads(path.read_text(encoding="utf-8"))
        if set(authored) != {"id", "background", "human_message"} or authored["id"] != spec["id"]:
            raise ValueError(f"{path.name}: must hold exactly id, background and human_message")
        case = {**spec, "background": authored["background"].strip(), "human_message": authored["human_message"].strip()}
        if check:
            found = problems(case)
            if found:
                raise ValueError(f"{spec['id']}: " + "; ".join(found))
        cases.append(case)
    return cases
