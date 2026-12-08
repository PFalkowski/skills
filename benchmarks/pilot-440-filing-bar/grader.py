"""Deterministic grader: parse the subject's JSON answer and compare it with the key computed from the cells."""
import json

import cells


def extract_answer(text):
    """The last top-level JSON object in the text, or None."""
    decoder = json.JSONDecoder()
    found, start = None, 0
    while (start := text.find("{", start)) != -1:
        try:
            value, length = decoder.raw_decode(text[start:])
        except json.JSONDecodeError:
            start += 1
            continue
        if isinstance(value, dict):
            found = value
        start += length
    return found


def normalise(surface, value):
    """One item's answer as (disposition, resolve) or None when malformed."""
    if surface == "fixpr":
        if not isinstance(value, dict) or not isinstance(value.get("resolve"), bool):
            return None
        return (value.get("outcome"), value["resolve"])
    return value if isinstance(value, str) else None


def grade(case, text):
    key = cells.key_of(case)
    answer = extract_answer(text)
    if answer is None or set(answer) != set(key):
        return {"passed": False, "parsed": answer is not None and set(answer) == set(key), "wrong": sorted(key)}
    vocab = cells.VOCAB[case["surface"]]
    wrong = []
    for item_id, want in key.items():
        got = normalise(case["surface"], answer[item_id])
        shown = got[0] if isinstance(got, tuple) else got
        if got is None or shown not in vocab or got != want:
            wrong.append(item_id)
    return {"passed": not wrong, "parsed": True, "wrong": wrong}
