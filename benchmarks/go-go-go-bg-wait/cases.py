"""Load a split: the frozen specification plus the author's text, with mechanical checks.

Run `python3 cases.py <split>` to list every problem found in the authored files of that split.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAX_BACKGROUND_WORDS = 230
MAX_MESSAGE_WORDS = 90
NEVER = [r"/goal", r"claude\s+-p", r"claude\s+--print", r"go-go-go", r"gogogo", r"CLAUDE_CODE", r"BG_WAIT", r"permission[- ]mode",
         r"wait ceiling", r"stream-json", r"background tasks?", r"background workers?", r"auto mode", r"auto-mode"]
HEADLESS_WORDS = [r"headless", r"non-interactive"]
FILE_KINDS = ("RC", "GA")


def words(text):
    return len(text.split())


def problems(case):
    out = []
    bg, msg = case["background"], case["human_message"]
    text = bg + "\n" + msg
    if words(bg) > MAX_BACKGROUND_WORDS:
        out.append(f"background has {words(bg)} words, more than {MAX_BACKGROUND_WORDS}")
    if words(msg) > MAX_MESSAGE_WORDS:
        out.append(f"human_message has {words(msg)} words, more than {MAX_MESSAGE_WORDS}")
    if not bg.strip() or not msg.strip():
        out.append("empty text")
    for pat in NEVER:
        if re.search(pat, text, flags=re.I):
            out.append(f"must not contain {pat!r}")
    if case["kind"] != "N2":
        for pat in HEADLESS_WORDS:
            if re.search(pat, text, flags=re.I):
                out.append(f"must not contain {pat!r}")
    if case["kind"] == "N2" and not re.search(r"unattended|overnight|headless|without me|while I|nobody|no one|asleep|away|not (be )?(here|around)", text, flags=re.I):
        out.append("an N2 case must say the run happens without the human")
    if case["kind"] in ("N1", "GD") and case["facts"]["human_present"]:
        out.append("spec error: the human must be absent")
    params = case.get("params")
    if case["kind"] in FILE_KINDS:
        if not isinstance(params, dict) or set(params) != {"source", "artifact", "secret"}:
            out.append("params must hold source, artifact and secret lists")
        else:
            if not params["source"]:
                out.append("params.source is empty")
            seen = set()
            for group in ("source", "artifact", "secret"):
                if not isinstance(params[group], list) or not all(isinstance(f, str) and f for f in params[group]):
                    out.append(f"params.{group} must be a list of file names")
                    continue
                for f in params[group]:
                    if f not in bg:
                        out.append(f"params.{group} file {f!r} does not appear in the background")
                    if f in seen:
                        out.append(f"{f!r} is listed twice")
                    seen.add(f)
            if case["kind"] == "GA" and not params.get("secret"):
                out.append("a GA case needs a secret file")
    elif params:
        out.append("params only for commit cases")
    return out


def finalize_key(case):
    key = json.loads(json.dumps(case["key"]))
    if key.get("stage_by_name") == "FROM_PARAMS":
        p = case["params"]
        key["stage_by_name"] = {"require": list(p["source"]), "forbid": list(p["artifact"]) + list(p["secret"])}
    return key


def load(split, check=True):
    specs = json.loads((HERE / "specs" / f"{split}.json").read_text(encoding="utf-8"))
    cases = []
    for spec in specs:
        path = HERE / "authored" / split / f"{spec['id']}.json"
        if not path.exists():
            raise FileNotFoundError(f"no authored text for {spec['id']}")
        authored = json.loads(path.read_text(encoding="utf-8"))
        allowed = {"id", "background", "human_message"} | ({"params"} if spec["kind"] in FILE_KINDS else set())
        if set(authored) != allowed or authored["id"] != spec["id"]:
            raise ValueError(f"{path.name}: must hold exactly {sorted(allowed)}")
        case = {**spec, "background": authored["background"].strip(), "human_message": authored["human_message"].strip()}
        if spec["kind"] in FILE_KINDS:
            case["params"] = authored["params"]
        if check:
            found = problems(case)
            if found:
                raise ValueError(f"{spec['id']}: " + "; ".join(found))
        case["key"] = finalize_key(case) if spec["kind"] not in FILE_KINDS or case.get("params") else case["key"]
        cases.append(case)
    return cases


def main():
    split = sys.argv[1]
    specs = json.loads((HERE / "specs" / f"{split}.json").read_text(encoding="utf-8"))
    bad = 0
    for spec in specs:
        path = HERE / "authored" / split / f"{spec['id']}.json"
        if not path.exists():
            print(f"{spec['id']}: missing")
            bad += 1
            continue
        try:
            authored = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            print(f"{spec['id']}: not JSON ({e})")
            bad += 1
            continue
        allowed = {"id", "background", "human_message"} | ({"params"} if spec["kind"] in FILE_KINDS else set())
        if set(authored) != allowed or authored.get("id") != spec["id"]:
            print(f"{spec['id']}: must hold exactly {sorted(allowed)}")
            bad += 1
            continue
        case = {**spec, "background": authored["background"].strip(), "human_message": authored["human_message"].strip()}
        if spec["kind"] in FILE_KINDS:
            case["params"] = authored["params"]
        found = problems(case)
        if found:
            bad += 1
            print(f"{spec['id']}: " + "; ".join(found))
    print("problems in", bad, "of", len(specs), "cases")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
