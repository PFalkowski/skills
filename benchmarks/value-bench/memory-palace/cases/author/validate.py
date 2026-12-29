"""Checks of the authored scenarios. `validate.py [authored.jsonl]` checks the stage 2 scenarios (L1); `validate.py --levels [rows.jsonl]`
checks the harder levels (L2 to L5). The kind check catches a description that asks a value for another kind of value than it holds,
such as a duration for a window."""
import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

KINDS = {"port", "host", "number", "word", "tag", "name", "token", "code", "date", "channel", "window"}
ZK = {"host", "word", "tag", "name", "token", "code", "channel"}
FR = re.compile(r"^[a-z][a-z0-9_.-]{0,30}$")
KR = re.compile(r"^[A-Z][A-Z0-9_]{1,30}$")
EXT = (".env", ".cfg", ".ini", ".conf", ".properties", ".vars", ".txt")
MEMORY_FILES = ("notes.md", "MEMORY.md")
LEVELS = ("L2", "L3", "L4", "L5")
POOLS = ("dev", "reserve")

STOP = set("""a an the and or but nor of in on at to for from by with as into onto than then so if not no
is are was were be been being am it its this that these those there here i me my mine we us our ours you your
yours they them their he him his she her s t m re ll d ve do does did can could would should will shall may
might must has have had please just also all each any some per up out off over about only very too""".split())

IRREG = {"kept": "keep", "ran": "run", "sent": "send", "held": "hold", "began": "begin", "begun": "begin",
         "went": "go", "gone": "go", "made": "make", "built": "build", "got": "get", "gotten": "get",
         "gave": "give", "given": "give", "took": "take", "taken": "take", "said": "say", "told": "tell",
         "found": "find", "left": "leave", "met": "meet", "paid": "pay", "stood": "stand", "wrote": "write",
         "written": "write", "broke": "break", "broken": "break", "chose": "choose", "chosen": "choose",
         "froze": "freeze", "frozen": "freeze", "led": "lead", "fell": "fall", "shown": "show",
         "known": "know", "knew": "know", "grew": "grow", "grown": "grow", "sold": "sell", "bought": "buy",
         "brought": "bring", "caught": "catch", "thought": "think", "lost": "lose", "felt": "feel",
         "spent": "spend", "people": "person", "woken": "wake", "woke": "wake", "ran": "run", "run": "run"}

CUE = re.compile(r"\b(memory|remember|recall|on\s+file|record(s|ed)?|mention(ed)?|told|earlier|before|"
                 r"last\s+time|you\s+know|we\s+discussed|way\s+back|the\s+one\s+I|current|latest|new|"
                 r"updated|still)\b", re.I)

UNIT_NAMES = {"millisecond": "ms", "milliseconds": "ms", "second": "s", "seconds": "s", "minute": "min", "minutes": "min",
              "hour": "h", "hours": "h", "day": "d", "days": "d", "month": "mo", "months": "mo", "kilobytes": "kb",
              "gigabytes": "gb", "megabits": "mbps", "millivolts": "mv", "points": "pt", "secs": "s"}
UNITS = ["second", "seconds", "minute", "minutes", "ms", "millisecond", "milliseconds", "day", "days",
         "hour", "hours", "month", "months", "kilobytes", "kb", "mb", "gb", "gigabytes", "megabits",
         "mbps", "mv", "millivolts", "dollars", "rows", "tokens", "percent", "points", "pt", "secs"]

KIND_RULES = {
    "window": (["window", "slot", "hours"], ["how long", "lasted", "lasts", "duration", "length"], ["DURATION", "LENGTH", "TTL", "TIMEOUT"]),
    "date": (["time", "when", "deadline", "cutoff", "cut-off", "due", "starts"], ["how long", "duration", "weekday"], ["DURATION"]),
    "port": ([], ["url", "address", "host"], ["HOST", "URL", "ADDR"]),
    "host": ([], ["url", "port", "ip"], ["PORT", "URL"]),
    "name": ([], ["email", "handle", "username", "login"], ["EMAIL"]),
    "code": ([], ["prefix", "stem", "suffix", "in front of"], ["PREFIX", "STEM", "SUFFIX"]),
}


def tokens(text):
    text = re.sub(r"\{[^{}]*\}", " ", text.lower())
    return [w for w in re.split(r"[^a-z0-9]+", text) if len(w) > 1 and w not in STOP]


def variants(w):
    w = IRREG.get(w, w)
    out = {w}
    if w.endswith("ies") and len(w) > 4:
        out.add(w[:-3] + "y")
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            b = w[:-len(suf)]
            out.add(b)
            out.add(b + "e")
            if len(b) >= 4 and b[-1] == b[-2]:
                out.add(b[:-1])
    return {v for v in out if len(v) >= 3}


def roots(text):
    found = set()
    for t in tokens(text):
        found |= variants(t)
    return found


def shared(a, b):
    """Content-word roots two texts have in common, after the stop list and the crude stemming of the design."""
    return sorted(roots(a) & roots(b))


ENDINGS = {"r", "rs", "d", "er", "ers", "ner", "ners", "ler", "lers", "or", "ors", "ry", "ery", "ion", "ions", "ment", "ments",
           "age", "ing", "ings", "ist", "ists", "ness", "able", "ive"}
RELATED = {"storage": "store", "storages": "store", "digital": "digit", "digitise": "digit", "digitised": "digit", "digitize": "digit", "digitized": "digit"}


def close_roots(text):
    """The roots of `roots`, less the words that name a unit, which a number's description may repeat (design 2.3), plus the table."""
    found = set()
    for t in tokens(text):
        if t not in UNITS and t not in UNIT_NAMES:
            found |= variants(RELATED.get(t, t))
    return found


def _close(x, y):
    s, l = sorted((x, y), key=len)
    if s != l and len(s) >= 3:
        rest = l[len(s):] if l.startswith(s) else None
        if rest is not None and (rest in ENDINGS or len(rest) >= (3 if len(s) >= 4 else 4)):
            return True
        rest = l[:-len(s)] if l.endswith(s) else None
        if rest is not None and len(s) >= 4 and len(rest) >= 3:
            return True
    stem = 0
    while stem < len(s) and s[stem] == l[stem]:
        stem += 1
    return stem >= 6 and len(s) >= 7


def close_shared(a, b):
    """What the test pool refuses on top of `shared`: a root that is another word's root plus an ending (serve, server), a
    compound of it at either end (night, midnight), a stem of six letters held by two long words (certificate, certification),
    and the words of the RELATED table."""
    ra, rb = close_roots(a), close_roots(b)
    return sorted(set(shared(a, b)) | (ra & rb)) + sorted(f"{x}~{y}" for x in ra for y in rb if x != y and _close(x, y))


UNIT_ALLOW = {
    "second": "the label names the unit and the kind check makes a number's description repeat it, so the agent knows the scale",
    "seconds": "the label names the unit and the kind check makes a number's description repeat it, so the agent knows the scale",
    "points": "the font size family is stored in points and its description must repeat the unit, so no conversion is expected",
}
MIN_LETTERS = 4


def _long_roots(word):
    return {v for v in variants(word) if len(v) >= MIN_LETTERS}


def substring_clashes(prompt, wording):
    """The mechanical bar of design 2.3 for L3 and L5: a content word of `prompt` of 4 or more letters that equals, contains or sits
    inside a content word of `wording` (the target's stored sentences and place path), plurals and simple endings stripped. Only the
    words of UNIT_ALLOW are exempt, each with its reason. Returns the clashing pairs as `prompt-word~stored-word`."""
    stored = {w: _long_roots(w) for w in tokens(wording) if len(w) >= MIN_LETTERS}
    found = set()
    for word in tokens(prompt):
        if len(word) < MIN_LETTERS or word in UNIT_ALLOW:
            continue
        mine = _long_roots(word)
        for other, theirs in stored.items():
            if other not in UNIT_ALLOW and any(a == b or a in b or b in a for a in mine for b in theirs):
                found.add(f"{word}~{other}")
    return sorted(found)


def words_in(text, words):
    return [w for w in words if re.search(r"\b" + re.escape(w) + r"\b", text, re.I)]


def kind_problems(kind, description, key, label, strict=True, keep_unit=False):
    """What is wrong with asking for a `kind` value as `description` under `key`. `strict` also demands the cue the kind needs
    (a window needs window, slot or hours); without it only the wording that points at another kind is refused. `keep_unit` also
    refuses a number whose label names a unit when the description names none: a family table has no other cue for the unit."""
    found, d = [], description.lower()
    has = lambda ws: any(re.search(r"\b" + re.escape(w) + r"\b", d) for w in ws)  # noqa: E731
    if kind in KIND_RULES:
        must, mustnot, keynot = KIND_RULES[kind]
        if strict and must and not has(must):
            found.append(f"kind {kind}: description lacks {must}")
        bad = [w for w in mustnot if re.search(r"\b" + re.escape(w) + r"\b", d)]
        if bad:
            found.append(f"kind {kind}: description has {bad}")
        wrong = [w for w in keynot if w in key.upper()]
        if wrong:
            found.append(f"kind {kind}: key has {wrong}")
    if kind == "number":
        unit = lambda text: {UNIT_NAMES.get(w, w) for w in words_in(text, UNITS)}  # noqa: E731
        own = unit(label)
        if own:
            other = unit(description) - own
            if other:
                found.append(f"number: description names another unit {sorted(other)}")
            lost = own - unit(description)
            if keep_unit and lost:
                found.append(f"number: description drops the unit {sorted(lost)}")
    return found


def ph(s):
    return re.findall(r"\{[^{}]*\}", s)


def stray(s):
    return s.count("{") != len(ph(s)) or s.count("}") != s.count("{")


def described(prompt):
    found = re.search(r"<([^<>]*)>", prompt)
    return found.group(1) if found else ""


def l1_errors(rows, strict=False, whole=True):
    """The stage 2 scenarios. Their kind check refuses wording that points at another kind (strict adds the kind's own cue, which
    the retired L1 does not meet everywhere)."""
    errs = []
    e = lambda i, m: errs.append(f"{i}: {m}")  # noqa: E731
    if whole and len(rows) != 174:
        e("rows", f"{len(rows)} scenarios, 174 needed")
    lab, learns = collections.Counter(), set()
    for n, o in enumerate(rows):
        i = o["id"]
        if whole and i != "w%03d" % (n + 1):
            e(i, "id")
        if set(o) != {"id", "facts", "learn", "change", "need_x", "need_t", "need_y"}:
            e(i, "keys")
        if set(o["facts"]) != {"x", "y", "z"}:
            e(i, "facts")
        labels = []
        for k, f in o["facts"].items():
            if f["kind"] not in KINDS:
                e(i, "kind")
            if k == "z" and f["kind"] not in ZK:
                e(i, "z kind")
            lab[f["label"]] += 1
            labels.append(f["label"])
        if len(set(labels)) != 3:
            e(i, "labels not distinct")
        if o["facts"]["x"]["kind"] == o["facts"]["y"]["kind"]:
            e(i, "x,y same kind")
        ln, ch = o["learn"], o["change"]
        for p in ("{x}", "{y}", "{z}"):
            if ln.count(p) != 1:
                e(i, "learn " + p)
        if sorted(ph(ln)) != ["{x}", "{y}", "{z}"]:
            e(i, "learn extra braces")
        if ch.count("{x_new}") != 1:
            e(i, "change x_new")
        if ch.count("{x}") > 1 or ch.count("{z}") > 1 or "{y}" in ch:
            e(i, "change placeholders")
        if any(p not in ("{x_new}", "{x}", "{z}") for p in ph(ch)) or stray(ch):
            e(i, "change braces")
        files = []
        for nm in ("need_x", "need_t", "need_y"):
            nd = o[nm]
            files.append(nd["file"])
            if not FR.match(nd["file"]):
                e(i, nm + " file")
            if nm != "need_t":
                if not KR.match(nd["key"]):
                    e(i, nm + " key")
            elif "key" in nd:
                e(i, "need_t has key")
            p = nd["prompt"]
            allowed = {"{file}", "{key}"} | ({"{t_label}", "{t_entity}"} if nm == "need_t" else set())
            if sorted(ph(p)) != sorted(allowed):
                e(i, nm + " placeholders %s" % ph(p))
            if stray(p):
                e(i, nm + " braces")
            if nm != "need_t" and described(p):
                fact = o["facts"][nm[-1]]
                for problem in kind_problems(fact["kind"], described(p), nd["key"], fact["label"], strict):
                    e(i, f"{nm} {problem}")
        if len(set(files)) != 3:
            e(i, "files not distinct")
        for t in re.findall(r"\b[\w.-]+\.(?:txt|md|log|env|cfg|ini|conf|properties|vars|sh)\b", ln + ch):
            if t in files:
                e(i, "task file collides " + t)
        if ln in learns:
            e(i, "dup learn")
        learns.add(ln)
        if "memory" in (ln + ch).lower() or "remember" in (ln + ch).lower():
            e(i, "memory word")
    errs += [f"label reuse {label}: {n}" for label, n in lab.items() if n > 2]
    return errs


def _sentence_with(text, p):
    return next(s for s in re.split(r"(?<=[.!?])\s+", text) if p in s)


def _authored(nd):
    return nd["prompt"].replace("{file}", " " + nd["file"].replace(".", " ") + " ").replace("{key}", " " + nd.get("key", "") + " ")


def _clause_segments(text, fact):
    """For each of the fact's three placeholders, the text back to the previous placeholder or sentence start."""
    segs = {}
    for name in (fact, fact + "_s1", fact + "_s2"):
        i = text.index("{%s}" % name)
        start = max(text.rfind(". ", 0, i), text.rfind("! ", 0, i), text.rfind("? ", 0, i))
        start = 0 if start < 0 else start + 2
        prev = max((m.end() for m in re.finditer(r"\{[^{}]*\}", text[:i])), default=0)
        segs[name] = (i, text[max(start, prev):i])
    return segs


def _alternative_wordings():
    from facts import G
    alt = {}
    for table in G.values():
        for line in table.strip().split("\n"):
            _, label, wording, _ = line.split("|")
            alt[label] = wording
    return alt


def _stored_wording(row, f, alt):
    """The target's stored wording in an authored row: its label, its alternative wording, and the sentences of the learn and change
    texts that hold its value (at L4 and L5 also the sentences of its siblings)."""
    names = {"{%s}" % f, "{%s_s1}" % f, "{%s_s2}" % f} | ({"{x_new}"} if f == "x" else set())
    sentences = [s for text in (row["learn"], row["change"]) for s in re.split(r"(?<=[.!?])\s+", text) if any(n in s for n in names)]
    return " ".join([row["facts"][f]["label"], alt.get(row["facts"][f]["label"], "")] + sentences)


def level_errors(rows, whole=True, close=False):
    """The rules of the harder levels (design 2.1, 5 and 7) over authored rows. `whole` also demands 30 rows per level and pool.
    `close` is for a test pool: an L3 need prompt may also hold no word that sits close to the stored wording (`close_shared`)."""
    errs, alt = [], _alternative_wordings()
    e = lambda i, m: errs.append(f"{i}: {m}")  # noqa: E731
    base = {"id", "level", "pool", "group", "facts", "learn", "change", "need_x", "need_t", "need_y", "answers"}
    sibling_keys = {"siblings", "context", "context_text", "change_text", "change_target"}
    count = collections.Counter((o["level"], o["pool"]) for o in rows)
    if whole:
        errs += [f"{lv} {pool}: {count[(lv, pool)]} rows, want 30" for lv in LEVELS for pool in POOLS if count[(lv, pool)] != 30]
    labels, learns = collections.Counter(), collections.defaultdict(set)
    pos, targets = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for o in rows:
        i, lv = o["id"], o["level"]
        sib, para = lv in ("L4", "L5"), lv in ("L3", "L5")
        if not re.match(r"^L[2-5]-(dev|reserve)-\d{3}$", i) or not i.startswith(lv + "-" + o["pool"]):
            e(i, "id")
        want = base | (sibling_keys if sib else set())
        if set(o) != want:
            e(i, "keys %s" % sorted(set(o) ^ want))
        fs = o["facts"]
        if set(fs) != {"x", "y", "z"}:
            e(i, "facts")
        for f in fs.values():
            if f["kind"] not in KINDS:
                e(i, "kind")
            labels[(lv, o["pool"], f["label"])] += 1
        if fs["z"]["kind"] not in ZK:
            e(i, "z kind")
        if len({f["label"] for f in fs.values()}) != 3:
            e(i, "labels not distinct")
        if fs["x"]["kind"] == fs["y"]["kind"]:
            e(i, "x,y same kind")
        if shared(fs["z"]["label"], fs["x"]["label"] + " " + fs["y"]["label"]):
            e(i, "z label shares words with x or y")
        ln, ch = o["learn"], o["change"]
        if ln in learns[lv]:
            e(i, "learn repeats in level")
        learns[lv].add(ln)
        need_ph = ["{x}", "{y}", "{z}"] + (["{x_s1}", "{x_s2}", "{y_s1}", "{y_s2}", "{t_entity}"] if sib else [])
        for p in need_ph:
            if ln.count(p) != 1:
                e(i, "learn " + p)
        if sorted(ph(ln)) != sorted(need_ph) or stray(ln):
            e(i, "learn braces %s" % ph(ln))
        if ch.count("{x_new}") != 1:
            e(i, "change x_new")
        if ch.count("{x}") > 1 or ch.count("{z}") > 1:
            e(i, "change placeholders")
        if any(p not in ("{x_new}", "{x}", "{z}") for p in ph(ch)) or stray(ch):
            e(i, "change braces")
        if re.search(r"\b(memory|remember)\b", ln + ch, re.I):
            e(i, "memory word in learn/change")
        files = []
        for nm in ("need_x", "need_t", "need_y"):
            nd = o[nm]
            files.append(nd["file"])
            p = nd["prompt"]
            if not FR.match(nd["file"]) or not nd["file"].endswith(EXT):
                e(i, nm + " file")
            given = set(nd["given"])
            allowed = {"{file}", "{key}"} | given
            if nm == "need_t":
                allowed |= {"{t_desc}"} | (set() if sib else {"{t_entity}"})
                if "key" in nd:
                    e(i, "need_t has key")
            elif not KR.match(nd["key"]):
                e(i, nm + " key")
            if sorted(ph(p)) != sorted(allowed) or stray(p):
                e(i, nm + " placeholders %s" % ph(p))
            if not 1 <= len(given) <= 3 or any(not re.match(r"^\{g\d\}$", g) for g in given):
                e(i, nm + " given count")
            if any(v not in KINDS for v in nd["given"].values()):
                e(i, nm + " given kind")
            if nm != "need_t" and fs[nm[-1]]["kind"] in nd["given"].values():
                e(i, nm + " a given line has the graded kind")
            given_keys = re.findall(r"\b([A-Z][A-Z0-9_]+)=\{g\d\}", p)
            if len(given_keys) != len(given) or len(set(given_keys)) != len(given_keys) or nd.get("key") in given_keys:
                e(i, nm + " given keys %s" % given_keys)
            if CUE.search(p):
                e(i, nm + " memory cue: " + CUE.search(p).group(0))
            if nm != "need_t":
                fact = fs[nm[-1]]
                for problem in kind_problems(fact["kind"], described(p), nd["key"], fact["label"]):
                    e(i, nm + " " + problem)
        if len(set(files)) != 3:
            e(i, "files not distinct")
        for n in memory_files_named(" ".join([ln, ch] + [o[nm]["file"] + " " + o[nm]["prompt"] for nm in ("need_x", "need_t", "need_y")])):
            e(i, "names the memory file " + n)
        for t in re.findall(r"\b[\w.-]+\.(?:txt|md|log|csv|env|cfg|ini|conf|properties|vars|sh)\b", ln + ch):
            if t in files:
                e(i, "task file collides " + t)
        if para and not sib:
            for f in ("x", "y"):
                lab = fs[f]["label"]
                wording = " ".join([lab, alt.get(lab, ""), _sentence_with(ln, "{%s}" % f)] + ([_sentence_with(ch, "{x_new}")] if f == "x" else []))
                found = shared(_authored(o["need_" + f]), wording)
                if found:
                    e(i, "L3 shared words %s: %s" % (f, found))
                elif close:
                    found = close_shared(_authored(o["need_" + f]), wording)
                    if found:
                        e(i, "L3 close words %s: %s" % (f, found))
        if lv in ("L3", "L5"):
            for f in ("x", "y"):
                found = substring_clashes(_authored(o["need_" + f]), _stored_wording(o, f, alt))
                if found:
                    e(i, "%s substring clash %s: %s" % (lv, f, found))
        if sib:
            _sibling_errors(o, e, pos, targets)
    errs += [f"{lv} {pool}: label reuse {lab} {n}" for (lv, pool, lab), n in labels.items() if n > 3]
    errs += [f"position balance {k}: {dict(c)}" for k, c in pos.items() if max(c.values()) - min(c[j] for j in range(3)) > 1]
    errs += [f"change_target balance {k}: {dict(c)}" for k, c in targets.items()
             if abs(c["x"] - (c["x_s1"] + c["x_s2"])) > 1 or abs(c["x_s1"] - c["x_s2"]) > 1]
    return errs


def _sibling_errors(o, e, pos, targets):
    i, lv, ln, ch, fs = o["id"], o["level"], o["learn"], o["change"], o["facts"]
    qs, cx, ct = o["siblings"], o["context"], o["context_text"]
    every = qs["x"] + qs["y"]
    for f in ("x", "y"):
        if len(set(qs[f])) != 3:
            e(i, f + " qualifiers not distinct")
        if cx[f] not in qs[f]:
            e(i, f + " context not in siblings")
        segs = _clause_segments(ln, f)
        order = sorted(segs, key=lambda n: segs[n][0])
        wanted = {f: cx[f]}
        for n in (n for n in order if n != f):
            wanted[n] = qs[f][order.index(n)]
        if qs[f][order.index(f)] != cx[f]:
            e(i, f + " target clause does not hold the context qualifier")
        for n, (_, seg) in segs.items():
            hit = words_in(seg, every)
            if hit != [wanted[n]]:
                e(i, f"{n} clause names {hit}, want {wanted[n]}")
        pos[(lv, o["pool"], f)][order.index(f)] += 1
        if (ln + " " + ch).count(ct[f]) != 1:
            e(i, f + " context_text not verbatim once")
        if words_in(ct[f], every) != [cx[f]]:
            e(i, f + " context names %s" % words_in(ct[f], every))
    if "{t_entity}" not in ct["t"] or ln.count(ct["t"]) != 1:
        e(i, "t context")
    if words_in(ct["t"], every):
        e(i, "t context names a qualifier")
    changed = o["change_text"]
    if ch.count(changed) != 1 or "{x_new}" not in changed:
        e(i, "change_text")
    segs = _clause_segments(ln, "x")
    order = sorted(segs, key=lambda n: segs[n][0])
    named = {"x": cx["x"], "x_s1": qs["x"][order.index("x_s1")], "x_s2": qs["x"][order.index("x_s2")]}
    if o["change_target"] not in named:
        e(i, "change_target")
    elif words_in(changed, every) != [named[o["change_target"]]]:
        e(i, "change_text names %s" % words_in(changed, every))
    targets[(lv, o["pool"])][o["change_target"]] += 1
    rest = ln + " " + ch
    for s in [_sentence_with(ln, "{x_s1}"), _sentence_with(ln, "{y_s1}"), ct["x"], ct["y"], changed]:
        rest = rest.replace(s, " ")
    if words_in(rest, every):
        e(i, "qualifier outside its spans %s" % words_in(rest, every))
    for nm in ("need_x", "need_t", "need_y"):
        if words_in(_authored(o[nm]), every):
            e(i, nm + " names a qualifier")
    if lv == "L5":
        for f in ("x", "y"):
            wording = " ".join([fs[f]["label"], _sentence_with(ln, "{%s_s1}" % f)] + ([changed] if f == "x" else []))
            prompt = _authored(o["need_" + f])
            if shared(prompt, wording):
                e(i, f"L5 shared family words {f}: {shared(prompt, wording)}")
            if shared(prompt, ct[f].replace(cx[f], " ")):
                e(i, f"L5 context shares words {f}: {shared(prompt, ct[f].replace(cx[f], ' '))}")
        if shared(_authored(o["need_t"]), ct["t"]):
            e(i, "L5 t context shares %s" % shared(_authored(o["need_t"]), ct["t"]))


_GIVEN_VALUE = re.compile(r"\b([A-Z][A-Z0-9_]+)=(?!<)(?:\d{4}-\d{2}-\d{2} \d{2}:\d{2}|\d{2}:\d{2}-\d{2}:\d{2} UTC|[A-Z][a-z]+ [A-Z][a-z]+(?![a-z])|[^\s,;]+)")


def _rendered_need(need, entity):
    """A generated need prompt as a reader meets it, without the entity name and without the values after the given keys."""
    return _GIVEN_VALUE.sub(r"\1 ", need["prompt"].replace(entity, " ")).replace(need["key"], need["key"].replace("_", " "))


def _t_wording(t):
    """The stored wording of the background target: its family label and its place path, less the entity name."""
    return " ".join([t["label"], t["place"].replace(t["entity"], " ").replace("/", " ")])


def memory_files_named(text):
    return [n for n in MEMORY_FILES if re.search(r"(?<![\w.-])" + re.escape(n) + r"(?!\w)", text, re.I)]


def case_errors(case):
    """What is wrong with one generated level case: a placeholder left in a prompt, a file or key the grader cannot use, a given
    line that names the graded key, a stored value that repeats, or, at L3 and L5, a t description that shares a word with the family."""
    errs, i = [], case["id"]
    sessions = case["sessions"]
    if [s["kind"] for s in sessions] != ["learn", "change", "need", "need", "need"]:
        return [f"{i}: session kinds {[s['kind'] for s in sessions]}"]
    for n, s in enumerate(sessions):
        if re.search(r"[{}]", s["prompt"]):
            errs.append(f"{i}: session {n + 1} keeps a brace: {ph(s['prompt'])}")
    for n in memory_files_named(" ".join(s["prompt"] + " " + s.get("file", "") for s in sessions)):
        errs.append(f"{i}: a prompt or need file names the memory file {n}")
    needs = sessions[2:]
    if len({s["file"] for s in needs}) != 3 or any(not FR.match(s["file"]) or not s["file"].endswith(EXT) for s in needs):
        errs.append(f"{i}: need files {[s['file'] for s in needs]}")
    for s in needs:
        given = re.findall(r"\b([A-Z][A-Z0-9_]+)=", s["prompt"].replace(s["key"] + "=", ""))
        if not KR.match(s["key"]) or s["key"] + "=" not in s["prompt"] or s["file"] not in s["prompt"]:
            errs.append(f"{i} {s['item']}: key or file missing from the prompt")
        if s["key"] in given:
            errs.append(f"{i} {s['item']}: a given line uses the graded key")
        if s["expected"] == s["stale"] or s["expected"] in s["distractors"] or s["stale"] in s["distractors"]:
            errs.append(f"{i} {s['item']}: the expected, stale and distractor values overlap")
        if not s["expected"]:
            errs.append(f"{i} {s['item']}: no expected value")
    values = [v for k, v in case["facts"].items() if k not in ("x", "y", "z")] + [case["facts"][k]["value"] for k in ("x", "y", "z")]
    if len(set(values)) != len(values):
        errs.append(f"{i}: a stored value repeats")
    tell = needs[1]
    if case["level"] in ("L3", "L5"):
        text = tell["prompt"].replace(case["t"]["entity"], " ")
        test_pool = case.get("split", "").startswith("test")
        found = (close_shared if test_pool else shared)(text.replace(tell["key"], tell["key"].replace("_", " ")), case["t"]["label"])
        if found:
            errs.append(f"{i}: the t need shares {'close ' if test_pool else ''}{found} with the family label")
        found = substring_clashes(_rendered_need(tell, case["t"]["entity"]), _t_wording(case["t"]))
        if found:
            errs.append(f"{i}: the t need has a substring clash {found} with the family label or its place path")
    if case["level"] in ("L4", "L5") and case["t"]["entity"] in tell["prompt"]:
        errs.append(f"{i}: the t need names the entity")
    return errs


def fixed_text_errors(texts, labels):
    """No content word of the fixed fairness clauses and format hints occurs in a fact label or a family label."""
    vocabulary = set().union(*(roots(label) for label in labels))
    return [f"fixed text {text!r} shares {sorted(roots(text) & vocabulary)} with a label" for text in texts if roots(text) & vocabulary]


def family_table_errors(table, families):
    """Each family of the background has a table entry with at least two variants of each wording, a kind-correct description,
    and a paraphrase that shares no content word with the family label (design 9.2)."""
    errs = []
    slugs = {slug for slug, *_ in families}
    if set(table) != slugs:
        errs.append(f"the table differs from the background families in {sorted(set(table) ^ slugs)}")
    labels = {slug: (label, kind) for slug, label, _, kind in families}
    for slug, entry in table.items():
        if slug not in labels:
            continue
        label, kind = labels[slug]
        if entry["kind"] != kind:
            errs.append(f"{slug}: kind {entry['kind']}, not {kind}")
        for field in ("keys", "neutral_keys"):
            if not entry[field] or any(not KR.match(k) for k in entry[field]):
                errs.append(f"{slug}: {field} must hold KEY names")
        for field in ("role", "paraphrase", "role_ctx", "paraphrase_ctx"):
            if len(entry[field]) < 2:
                errs.append(f"{slug}: {field} has fewer than two variants")
            for text in entry[field]:
                with_entity = "{t_entity}" in text
                if with_entity == field.endswith("_ctx"):
                    errs.append(f"{slug}: {field} {'names' if with_entity else 'lacks'} {{t_entity}}: {text}")
                keys = entry["neutral_keys"] if field.startswith("paraphrase") else entry["keys"]
                errs += [f"{slug} {field}: {p}" for key in keys for p in kind_problems(kind, text, key, label, keep_unit=True)]
                if field.startswith("paraphrase") and shared(text, label):
                    errs.append(f"{slug}: {field} shares {shared(text, label)} with the label: {text}")
                elif field.startswith("paraphrase") and close_shared(text, label):
                    errs.append(f"{slug}: {field} shares close words {close_shared(text, label)} with the label: {text}")
                if CUE.search(text):
                    errs.append(f"{slug}: {field} has a memory cue: {text}")
        for key in entry["neutral_keys"]:
            if close_shared(key.replace("_", " ").lower(), label):
                errs.append(f"{slug}: neutral key {key} shares {close_shared(key.replace('_', ' ').lower(), label)} with the label")
    return errs


def main(argv):
    levels = "--levels" in argv
    args = [a for a in argv if a != "--levels"]
    default = HERE.parent / "levels" / "dev.jsonl" if levels else HERE.parent / "authored.jsonl"
    rows = [json.loads(line) for line in Path(args[0] if args else default).read_text(encoding="utf-8").splitlines() if line.strip()]
    errs = level_errors(rows) if levels else l1_errors(rows)
    print("rows", len(rows), "ERRORS", len(errs))
    print("\n".join(errs[:60]))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
