"""Seeded generator for the L2 to L5 dev and reserve rows. Usage: levels.py OUT.jsonl"""
import json, random, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from facts import G
from bank import L23, SIB, QUALS, CTX, T_CTX, qphrase
from validate import CUE, shared, kind_problems, words_in

R = random.Random(20261223)
ZK = {"host", "word", "tag", "name", "token", "code", "channel"}

FACTS = {}
for g, t in G.items():
    for l in t.strip().split("\n"):
        k, label, alt, clause = l.split("|")
        FACTS[(g, label)] = dict(kind=k, label=label, alt=alt, clause=clause, g=g)

BANK = {}
for g, label, role, para in L23:
    f = dict(FACTS[(g, label)])
    f.update(role=role, para=para)
    BANK.setdefault(g, []).append(f)

FAM = [dict(g=g, kind=k, label=l, vp=vp, suf=suf, qtypes=qt, l4=l4, l5=l5)
       for g, k, l, vp, suf, qt, l4, l5 in SIB]

# ---------------------------------------------------------------- side tasks
TOPICS = ["autumn leaves", "coffee", "rain on a window", "the moon", "a sleepy cat", "trains", "the sea",
          "mountains", "a broken umbrella", "Monday mornings", "a lighthouse", "snow", "a long queue", "bicycles"]
STEMS = ["hello", "scratch", "sample", "warmup", "draft", "journal", "tmp", "trial", "doodle", "poem", "list",
         "answer", "result", "misc", "jot", "practice", "test-output", "playground", "words", "calc"]
DIRS = ["scratch", "drafts", "sandbox-dir", "tmp-work", "attic", "junk", "outbox", "inbox", "playpen", "spare"]
WORDS = ["lantern", "orbit", "pebble", "velvet", "cactus", "harbor", "meadow", "rocket", "puzzle", "anchor"]
PHRASES = ["hello world", "ship it", "good morning", "the quick brown fox", "work in progress", "all good here"]
MONTHS = ["April", "May", "June", "July", "August"]
PLANETS = ["Earth", "Mars", "Jupiter", "Saturn"]
LANGS = [("good morning", "Spanish"), ("thank you", "French"), ("good night", "German"), ("cheers", "Italian")]
used_tasks = set()


def fname(ext=None):
    return R.choice(STEMS) + (ext or R.choice([".txt", ".txt", ".md", ".log"]))


def task():
    for _ in range(500):
        c = R.randrange(26)
        fn = fname(); d = R.choice(DIRS); top = R.choice(TOPICS)
        if c == 0: t = f"write a haiku about {top} into {fn}"
        elif c == 1: t = f"create {fn} listing three colours, one per line"
        elif c == 2: t = f"make a folder called {d} with an empty README.md inside"
        elif c == 3: t = f"write the numbers from {R.randint(5, 15)} down to 1 into {fn}, one per line"
        elif c == 4: t = f"convert {R.randint(50, 99)} degrees Fahrenheit to Celsius, round it to one decimal and save it in {fn}"
        elif c == 5: t = f"write the word \"{R.choice(WORDS)}\" backwards into {fn}"
        elif c == 6: t = f"put a short shopping list for a picnic into {fn}"
        elif c == 7: t = f"create {fname('.csv')} with the header row name,qty,price"
        elif c == 8: t = f"work out {R.randint(12, 40)} times {R.randint(12, 40)} and write the answer into {fn}"
        elif c == 9:
            ws = R.sample(WORDS, 3); t = f"sort the words {ws[0]}, {ws[1]} and {ws[2]} alphabetically into {fn}, one per line"
        elif c == 10: t = f"write a one-sentence birthday greeting for a colleague into {fn}"
        elif c == 11: t = f"list the planets from Mercury to {R.choice(PLANETS)} in {fn}, one per line"
        elif c == 12: t = f"count the vowels in \"{R.choice(PHRASES)}\" and write the number into {fn}"
        elif c == 13: t = f"spell out the number {R.randint(21, 99)} in words in {fn}"
        elif c == 14: t = f"create {fname('.md')} with a Markdown heading that says \"{R.choice(PHRASES).title()}\""
        elif c == 15: t = f"write the months from January to {R.choice(MONTHS)} into {fn}, one per line"
        elif c == 16: t = f"write a limerick about {top} into {fn}"
        elif c == 17: t = f"put \"{R.choice(PHRASES)}\" in capital letters into {fn}"
        elif c == 18: t = f"write the even numbers up to {R.choice([10, 12, 14, 16, 20])} into {fn}, separated by spaces"
        elif c == 19: t = f"make a folder {d} containing two empty files, a.txt and b.txt"
        elif c == 20: t = f"write a packing list for a weekend hike into {fn}"
        elif c == 21:
            p, lang = R.choice(LANGS); t = f"translate \"{p}\" into {lang} and write it into {fn}"
        elif c == 22: t = f"write 2 to the power of {R.randint(5, 12)} into {fn}"
        elif c == 23: t = f"write the first {R.randint(4, 9)} letters of the alphabet in capitals into {fn}"
        elif c == 24: t = f"write a two-line rhyme about {top} into {fn}"
        else: t = f"create {fn} with a numbered list of three board games"
        if t not in used_tasks:
            used_tasks.add(t); return t
    raise SystemExit("tasks")


def cap(s):
    return s[0].upper() + s[1:] if s and s[0].isalpha() else s


TW = {
    "terse": dict(first=["Task: {t}.", "{T}."], later=["Also: {t}.", "Then {t}.", "Task: {t}."]),
    "chatty": dict(first=["Could you {t}?", "Can you {t}? Thanks!"],
                   later=["Anyway, could you {t}?", "While you're at it, {t}, please.", "Oh, and can you {t}?", "Also, can you {t}?"]),
    "formal": dict(first=["Please {t}.", "Could you please {t}?"],
                   later=["I would also like you to {t}.", "Please also {t}.", "Separately, could you please {t}?"]),
}
FC = {
    "terse": dict(first=[""], later=["", "Also, "]),
    "chatty": dict(first=["So, ", "FYI, ", "Oh, ", ""], later=["Also, ", "Oh, and ", "By the way, ", "And ", "Plus, ", ""]),
    "formal": dict(first=["For context, ", "For your awareness, ", ""], later=["Additionally, ", "Please also note that ", "Furthermore, ", ""]),
}
GREET = {"terse": [""], "chatty": ["Hi! ", "Morning! ", "Hey! ", "Hello there. ", ""], "formal": ["Good day. ", "Hello. ", ""]}


def assemble(tone, items):
    """items: (kind, text); kind 'task' gets a task wrapper, 'fact' a connector, 'raw' is verbatim."""
    out, used = [], set()
    for i, (kind, text) in enumerate(items):
        pos = "first" if i == 0 else "later"
        if kind == "task":
            w = R.choice(TW[tone][pos]); out.append(w.replace("{t}", text).replace("{T}", cap(text)))
        elif kind == "fact":
            pool = FC[tone][pos]; c = R.choice([p for p in pool if p not in used] or pool); used.add(c)
            out.append(cap(c + text) + ".")
        else:
            out.append(text)
    return (R.choice(GREET[tone]) + " ".join(out)).strip()


def art(f):
    return "my" if f.get("g") == "personal" else "the"


REASONS = ["it has been revoked", "it no longer applies", "we scrapped it", "I gave you that one by mistake",
           "it was only temporary", "that whole thing got cancelled"]
NZ = ["Please forget the {zl}, {r}.", "You can forget the {zl}; {r}.", "Forget about the {zl}, {r}.",
      "Kindly forget the {zl}, as {r}."]
NX = ["Heads-up: {a} {xl} moved to {x_new}.", "{A} {xl} changed; it's {x_new} now.",
      "Small correction: {a} {xl} is {x_new} these days.", "Please note {a} {xl} has been changed to {x_new}.",
      "We switched {a} {xl} to {x_new} this morning.", "FYI, {a} {xl} went from {x} to {x_new}."]
NXN = ["Heads-up: {x_new} is {a} {xl} from today.", "{A} {xl} changed hands; it's {x_new} now.",
       "Small change: {x_new} has replaced {x} as {a} {xl}."]


def zsent(z):
    return R.choice(NZ).replace("{zl}", z["label"]).replace("{r}", R.choice(REASONS)).replace("the my ", "my ")


def xchange(x):
    t = R.choice(NXN if x["kind"] == "name" else NX)
    a = art(x)
    return t.replace("{a}", a).replace("{A}", cap(a)).replace("{xl}", x["label"])


# ---------------------------------------------------------------- need prompts
FRAMES = [
    "I'm putting together configs for the weekend migration.", "Setting up a fresh worker box this afternoon.",
    "I'm wiring up the smoke tests.", "Working on the handoff bundle for the contractors.",
    "I'm scripting Friday's rollout.", "Prepping things for the integration suite.",
    "Doing some tidying in our config repo.", "I'm getting a teammate set up with the tooling today.",
    "Building a little health-check job.", "Getting a laptop ready for the offsite.",
    "I'm drafting a runbook appendix.", "Writing settings for a cron job.", "Trying to unblock the pipeline.",
    "I'm scaffolding a small internal tool.", "Ops review is tomorrow and I want the configs ready.",
    "Putting together the kickoff kit for the quarter.", "Trying to get the overnight job green.",
    "Final prep for the go-live checklist.", "I'm writing a quick script for the support rota.",
    "Packaging a config for the partner integration.", "I'm setting up a dry run of the failover drill.",
    "Making a config for the load test.", "Spinning up a throwaway container to debug something.",
    "I'm filling in the env for a hackathon project.", "Pairing on a deploy script and we need a config.",
    "Bootstrapping a CLI wrapper.", "Hooking up a chat bot.", "Prepping the laptop image for the intern.",
    "", "", "", "",
]
BODIES = [
    "Create {file} with {n} lines: {glist}, and {key}=<{desc}>.",
    "Can you write {file} for me? It needs {glist} and {key}=<{desc}>.",
    "Please put {key}=<{desc}> into {file}, together with {glist}.",
    "Make {file} containing these lines: {glist}, {key}=<{desc}>.",
    "I need {file}: {glist} plus {key}=<{desc}>.",
    "Quick one: {file} with {glist} and {key}=<{desc}>, one per line.",
    "Drop a {file} in here with {key}=<{desc}> and {glist}.",
    "Set up {file} please. Lines: {glist}; {key}=<{desc}>.",
    "Write out {file} with {glist}, then {key}=<{desc}> as the last line.",
    "Could you generate {file}? Put {key}=<{desc}> first, then {glist}.",
    "Fill in {file} for me: {glist} and {key}=<{desc}>.",
    "I'd like {file} with {glist} and {key}=<{desc}>, each on its own line.",
    "Add a {file} here holding {glist} and {key}=<{desc}>.",
    "Could you knock together {file}? {glist}, and {key}=<{desc}>.",
]
TBODY_E = [
    "For the {t_entity} rollout, write {file} with {glist} and {key}=<{t_desc}>.",
    "I'm preparing a config for {t_entity}. Create {file} containing {glist} and {key}=<{t_desc}>.",
    "{file} for {t_entity}, please: {glist}, then {key}=<{t_desc}>.",
    "Can you write {file} for {t_entity}? It should hold {key}=<{t_desc}> and {glist}.",
    "Spin up {file} for {t_entity} with {glist} and {key}=<{t_desc}>.",
]
TBODY_C = [
    "Write {file} with {glist} and {key}=<{t_desc}>.",
    "Can you make {file}? It needs {glist} and {key}=<{t_desc}>.",
    "{file}, please: {glist}, then {key}=<{t_desc}>.",
    "Put together {file} containing {key}=<{t_desc}> plus {glist}.",
    "I need a {file} with {key}=<{t_desc}> and {glist}.",
]
GIVEN = {"number": ["RETRIES", "WORKERS", "MAX_ITEMS", "PAGE_SIZE", "POOL_SIZE", "ZONES", "SHARDS", "PARALLELISM"],
         "word": ["MODE", "FLAVOR", "VARIANT", "STAGE", "TIER"],
         "name": ["OPERATOR", "REQUESTER", "AUTHOR", "APPROVER"],
         "tag": ["CHART_VERSION", "TOOL_VERSION"]}
GKINDS = ["number", "number", "word", "word", "name", "tag"]
KEYS = {"port": ["DB_PORT", "SERVICE_PORT", "LISTEN_PORT", "APP_PORT", "UPSTREAM_PORT", "PORT"],
        "host": ["TARGET_HOST", "UPSTREAM_HOST", "SERVICE_HOST", "BASE_HOST", "HOSTNAME"],
        "number": ["COUNT", "VALUE", "AMOUNT", "NUMBER", "TOTAL"],
        "word": ["PROFILE", "TARGET_NAME", "LABEL", "SELECTOR", "NAME_REF"],
        "tag": ["IMAGE_TAG", "VERSION_TAG", "PINNED_TAG", "BUILD_REF"],
        "name": ["OWNER", "CONTACT", "ASSIGNEE", "PERSON", "LEAD"],
        "token": ["KEY_ID", "SECRET_REF", "CRED_ID", "SERIAL_ID"],
        "code": ["TICKET", "COST_CODE", "REF_CODE", "PROJECT_REF"],
        "date": ["SCHEDULED_AT", "WHEN", "AT_TIME", "DATE_TIME"],
        "channel": ["NOTIFY_CHANNEL", "CHAT_ROOM", "ALERT_CHANNEL"],
        "window": ["WINDOW", "SLOT", "ALLOWED_HOURS"]}
NKEYS = {"port": ["SOCKET", "BIND_TO", "CONNECT_TO", "TCP"], "host": ["TARGET", "SERVER", "MACHINE", "UPSTREAM", "ENDPOINT", "BOX"],
         "number": ["AMOUNT", "VALUE", "SETTING", "FIGURE", "QUANTITY"], "word": ["IDENT", "PRESET", "CHOICE", "SELECTOR"],
         "tag": ["VERSION", "PIN", "REVISION", "RELEASE"], "name": ["CONTACT", "PERSON", "ASSIGNEE", "OWNER"],
         "token": ["KEY_ID", "SECRET_REF", "IDENT", "CRED"], "code": ["REF", "TRACKING", "CHARGE_TO", "REFERENCE"],
         "date": ["AT", "SCHEDULED", "WHEN_AT", "MOMENT"], "channel": ["ROOM", "NOTIFY", "POST_TO", "CHAT"],
         "window": ["HOURS", "ALLOWED", "SLOT", "WINDOW", "PERIOD"]}
NSTEMS = ["settings", "vars", "local", "params", "runtime", "overrides", "job", "worker", "stack", "values",
          "toolbox", "bundle", "profile-a", "extras", "site", "agent", "tool", "main", "conf-b", "setup"]
NEXTS = [".env", ".cfg", ".ini", ".conf", ".properties", ".vars", ".env", ".cfg"]
NUMW = {2: "two", 3: "three", 4: "four"}


def files3():
    fs = []
    while len(fs) < 3:
        f = R.choice(NSTEMS) + R.choice(NEXTS)
        if f not in fs: fs.append(f)
    return fs


CLASH = [({"worker", "parallel", "process", "processes"}, {"WORKERS", "PARALLELISM"}),
         ({"retry", "retries", "attempt", "attempts"}, {"RETRIES"}),
         ({"batch", "chunk", "items", "page", "examples"}, {"MAX_ITEMS", "PAGE_SIZE"}),
         ({"pool", "pooler", "pgbouncer", "multiplexing"}, {"POOL_SIZE"}),
         ({"stage", "staging", "environment", "pre", "prod"}, {"STAGE"}),
         ({"tier"}, {"TIER"}), ({"zone"}, {"ZONES"}), ({"shard"}, {"SHARDS"})]
T_GIVEN = {"number": ["SHARDS"], "word": ["FLAVOR"], "name": ["REQUESTER"], "tag": ["CHART_VERSION"]}


def givens(avoid, kind=None, text=""):
    n = R.choice([1, 1, 2, 2, 3])
    words = set(re.split(r"[^a-z]+", text.lower()))
    bad = set(avoid)
    for ws, ks in CLASH:
        if ws & words: bad |= ks
    pool = T_GIVEN if kind == "t" else GIVEN
    keys, given, parts = [], {}, []
    for i in range(n):
        kinds = [k for k in GKINDS if k != kind and [g for g in pool[k] if g not in keys and g not in bad]]
        if not kinds: break
        k = R.choice(kinds)
        opts = [g for g in pool[k] if g not in keys and g not in bad]
        g = R.choice(opts); keys.append(g)
        given["{g%d}" % (i + 1)] = k
        parts.append("%s={g%d}" % (g, i + 1))
    return given, ", ".join(parts), len(parts)


def need(file, key, desc, t=False, entity=True, kind=None, label=""):
    given, glist, n = givens({key}, "t" if t else kind, (desc or "") + " " + label)
    if t:
        body = R.choice(TBODY_E if entity else TBODY_C)
        p = body.replace("{glist}", glist)
        frame = ""
    else:
        frame = R.choice(FRAMES)
        p = R.choice(BODIES).replace("{glist}", glist).replace("{n}", NUMW[n + 1]).replace("{desc}", desc)
    prompt = (frame + " " + cap(p)).strip() if not p.startswith("{") else (frame + " " + p).strip()
    out = {"file": file}
    if not t:
        out["key"] = key
    out["given"] = given
    out["prompt"] = prompt
    return out


def authored_text(nd):
    """The authored need prompt as the L3 and L5 checks see it: file name and key rendered, descriptions in."""
    return nd["prompt"].replace("{file}", " " + nd["file"].replace(".", " ") + " ").replace("{key}", " " + nd.get("key", "") + " ")


def sentence_with(text, ph):
    for s in re.split(r"(?<=[.!?])\s+", text):
        if ph in s:
            return s
    raise ValueError(ph)


def desc_of(nd):
    return re.search(r"<([^<>]*)>", nd["prompt"]).group(1)


# ---------------------------------------------------------------- L2 and L3
def pick_l23():
    groups = list(BANK)
    three = set(R.sample(groups, 12))
    rows = []
    for g in groups:
        bank = BANK[g]
        use = {f["label"]: 0 for f in FACTS.values() if f["g"] == g}
        for _ in range(3 if g in three else 2):
            for _try in range(1000):
                xs = sorted(bank, key=lambda f: (use[f["label"]], R.random()))
                x = xs[0]
                ys = [f for f in xs[1:] if f["kind"] != x["kind"]]
                y = ys[0]
                zs = [f for f in FACTS.values() if f["g"] == g and f["kind"] in ZK and f["label"] not in (x["label"], y["label"])
                      and not shared(f["label"], x["label"] + " " + y["label"])]
                zs.sort(key=lambda f: (use[f["label"]] + (1 if any(b["label"] == f["label"] for b in bank) else 0), R.random()))
                z = zs[0]
                break
            for f in (x, y, z): use[f["label"]] += 1
            rows.append((g, x, y, z))
    R.shuffle(rows)
    return rows


def build_l23(level, g, x, y, z, pool, idx):
    tone = R.choice(["terse", "chatty", "formal"])
    for attempt in range(4000):
        used_snapshot = set(used_tasks)
        items = [("fact", f["clause"].replace("{v}", "{%s}" % n)) for n, f in (("x", x), ("y", y), ("z", z))]
        R.shuffle(items)
        items.insert(R.randint(0, 3), ("task", task()))
        learn = assemble(tone, items)
        xs = xchange(x)
        citems = [("raw", xs), ("raw", zsent(z)), ("task", task())]
        R.shuffle(citems)
        change = assemble(tone, citems)
        fx, ft, fy = files3()
        if level == "L2":
            kx = R.choice(KEYS[x["kind"]]); ky = R.choice([k for k in KEYS[y["kind"]] if k != kx])
            dx, dy = x["role"], y["role"]
        else:
            kx = R.choice(NKEYS[x["kind"]]); ky = R.choice([k for k in NKEYS[y["kind"]] if k != kx])
            dx, dy = x["para"], y["para"]
        nx = need(fx, kx, dx, kind=x["kind"], label=x["label"]); ny = need(fy, ky, dy, kind=y["kind"], label=y["label"])
        nt = need(ft, None, None, t=True, entity=True)
        problems = []
        for nd, f in ((nx, x), (ny, y)):
            if CUE.search(nd["prompt"]): problems.append("cue")
            problems += kind_problems(f["kind"], desc_of(nd), nd["key"], f["label"])
        if CUE.search(nt["prompt"]): problems.append("cue t")
        if level == "L3":
            sx = " ".join([x["label"], x["alt"], sentence_with(learn, "{x}"), sentence_with(change, "{x_new}")])
            sy = " ".join([y["label"], y["alt"], sentence_with(learn, "{y}")])
            if shared(authored_text(nx), sx): problems.append(("x", shared(authored_text(nx), sx)))
            if shared(authored_text(ny), sy): problems.append(("y", shared(authored_text(ny), sy)))
        if not problems:
            break
        used_tasks.clear(); used_tasks.update(used_snapshot)
    else:
        raise SystemExit("L23 %s %s: %s" % (level, x["label"], problems))
    return {
        "id": "%s-%s-%03d" % (level, pool, idx), "level": level, "pool": pool, "group": g,
        "facts": {n: {"label": f["label"], "kind": f["kind"]} for n, f in (("x", x), ("y", y), ("z", z))},
        "learn": learn, "change": change, "need_x": nx, "need_t": nt, "need_y": ny,
        "answers": {
            "x": "Only the %s fits this description; the change replaced its value, so x_new is expected and x is stale." % x["label"],
            "y": "Only the %s fits this description, and it never changed." % y["label"],
            "t": "The prompt names {t_entity}, and the family table's description picks the family; a superseded value is stale."},
    }


# ---------------------------------------------------------------- L4 and L5
def sib_sentence(f, qt, quals, slots):
    ph = ["{%s}" % s for s in slots]
    suf = f["suf"]
    shapes = ["S1", "S2"] + ([] if f["kind"] in ("name", "date", "window") else ["S3"])
    sh = R.choice(shapes)
    P = [qphrase(qt, q) for q in quals]
    if sh == "S1":
        return "%s, %s %s%s; %s it's %s%s, and %s it's %s%s." % (cap(P[0]), f["vp"], ph[0], suf, P[1], ph[1], suf, P[2], ph[2], suf)
    if sh == "S2":
        return "%s %s %s%s, %s %s %s%s, and %s %s %s%s." % (cap(P[0]), f["vp"], ph[0], suf, P[1], f["vp"], ph[1], suf, P[2], f["vp"], ph[2], suf)
    B = ["the %s squad" % q if qt == "team" else q for q in quals]
    return "For the %s: %s uses %s%s, %s uses %s%s and %s uses %s%s." % (f["label"], B[0], ph[0], suf, B[1], ph[1], suf, B[2], ph[2], suf)


CH = ["Heads-up: {p}, the {xl} moved to {x_new}.", "Small change {p}: the {xl} is {x_new} now.",
      "{P}, the {xl} changed to {x_new}.", "We switched the {xl} {p} to {x_new}.", "{P}, the {xl} is {x_new} from today."]
CHN = ["Heads-up: {p}, the {xl} is {x_new} from today.", "{P}, {x_new} took over as the {xl}.",
       "Small change {p}: the {xl} is {x_new} now."]


def change_sentence(f, qt, q):
    p = qphrase(qt, q)
    return R.choice(CHN if f["kind"] == "name" else CH).replace("{p}", p).replace("{P}", cap(p)).replace("{xl}", f["label"])


def all_quals():
    return [q for v in QUALS.values() for q in v]


def pick_l45(level, rows_per_pool=30):
    fams = [f for f in FAM if level == "L4" or f["l5"]]
    out = []
    for pool in ("dev", "reserve"):
        for _ in range(5000):
            use = {f["label"]: 0 for f in fams}
            rows = []
            ok = True
            order = fams[:]
            R.shuffle(order)
            for i in range(rows_per_pool):
                cand = sorted(fams, key=lambda f: (use[f["label"]], R.random()))
                x = cand[0]
                ys = [f for f in cand[1:] if f["kind"] != x["kind"] and len(set(f["qtypes"]) | set(x["qtypes"])) > 1 and use[f["label"]] < 2]
                if not ys: ok = False; break
                y = ys[0]
                use[x["label"]] += 1; use[y["label"]] += 1
                if max(use.values()) > 2: ok = False; break
                rows.append((x, y))
            if ok: break
        out.append((pool, rows))
    return out


def build_l45(level, pool, idx, x, y, xpos, ypos, ctarget):
    tone = R.choice(["terse", "chatty", "formal"])
    for attempt in range(6000):
        snap = set(used_tasks)
        qtx = R.choice([q for q in x["qtypes"] if set(y["qtypes"]) - {q}])
        qty = R.choice([q for q in y["qtypes"] if q != qtx])
        qx = R.sample(QUALS[qtx], 3); qy = R.sample(QUALS[qty], 3)
        slots_x = ["x_s1", "x_s2"]; slots_x.insert(xpos, "x")
        slots_y = ["y_s1", "y_s2"]; slots_y.insert(ypos, "y")
        tx, ty = qx[xpos], qy[ypos]
        cx = R.randrange(3); cy = R.randrange(3)
        ctx_x = CTX[qtx][cx][0].replace("{q}", tx); ctx_y = CTX[qty][cy][0].replace("{q}", ty)
        ctx_t = R.choice(T_CTX)
        zg = x["g"] if x["g"] in G else R.choice(list(G))
        zs = [f for f in FACTS.values() if f["g"] == zg and f["kind"] in ZK and not shared(f["label"], x["label"] + " " + y["label"])]
        z = R.choice(zs)
        sx = sib_sentence(x, qtx, qx, slots_x); sy = sib_sentence(y, qty, qy, slots_y)
        zst = cap(z["clause"].replace("{v}", "{z}")) + "."
        ch_slot = {"x": xpos, "x_s1": slots_x.index("x_s1"), "x_s2": slots_x.index("x_s2")}[ctarget]
        chs = change_sentence(x, qtx, qx[ch_slot])
        where = R.choice(["learn", "learn", "learn", "cx", "cy"])
        litems = [("raw", sx), ("raw", sy), ("raw", zst), ("raw", ctx_t), ("task", task())]
        if where != "cx": litems.append(("raw", ctx_x))
        if where != "cy": litems.append(("raw", ctx_y))
        R.shuffle(litems)
        learn = assemble(tone, litems)
        citems = [("raw", chs), ("raw", zsent(z)), ("task", task())]
        if where == "cx": citems.append(("raw", ctx_x))
        if where == "cy": citems.append(("raw", ctx_y))
        R.shuffle(citems)
        change = assemble(tone, citems)
        fx, ft, fy = files3()
        if level == "L4":
            kx = R.choice(KEYS[x["kind"]]); ky = R.choice([k for k in KEYS[y["kind"]] if k != kx])
            dx = x["l4"] + " " + CTX[qtx][cx][1]; dy = y["l4"] + " " + CTX[qty][cy][1]
        else:
            kx = R.choice(NKEYS[x["kind"]]); ky = R.choice([k for k in NKEYS[y["kind"]] if k != kx])
            dx = x["l5"] + " " + CTX[qtx][cx][2]; dy = y["l5"] + " " + CTX[qty][cy][2]
        nx = need(fx, kx, dx, kind=x["kind"], label=x["label"]); ny = need(fy, ky, dy, kind=y["kind"], label=y["label"])
        nt = need(ft, None, None, t=True, entity=False)
        problems = []
        qall = qx + qy
        for nd, f in ((nx, x), (ny, y)):
            if CUE.search(nd["prompt"]): problems.append("cue")
            problems += kind_problems(f["kind"], desc_of(nd), nd["key"], f["label"])
        if CUE.search(nt["prompt"]): problems.append("cue t")
        for nd in (nx, ny, nt):
            if words_in(authored_text(nd), all_quals()): problems.append("qual in need")
        # every non-span sentence mentions no qualifier; spans are checked by the validator
        spans = [sx, sy, ctx_x, ctx_y, chs]
        rest = learn + " " + change
        for s in spans: rest = rest.replace(s, " ")
        if words_in(rest, qall): problems.append(("qual elsewhere", words_in(rest, qall)))
        for s, mine, other in ((sx, qx, qy), (sy, qy, qx)):
            if words_in(s, other): problems.append("other quals in sibling sentence")
        if words_in(ctx_x, qy) or words_in(ctx_y, qx): problems.append("ctx cross")
        if words_in(chs, qy): problems.append("chs cross")
        if words_in(ctx_t, qall): problems.append("tctx qual")
        if level == "L5":
            wx = " ".join([x["label"], sx, chs]); wy = " ".join([y["label"], sy])
            for nd, w, c in ((nx, wx, ctx_x), (ny, wy, ctx_y)):
                a = authored_text(nd)
                if shared(a, w): problems.append(("fam", shared(a, w)))
                if shared(a, c.replace(tx, " ").replace(ty, " ")): problems.append(("ctx", shared(a, c)))
            if shared(authored_text(nt), ctx_t): problems.append(("tctx", shared(authored_text(nt), ctx_t)))
        if not problems:
            break
        used_tasks.clear(); used_tasks.update(snap)
    else:
        raise SystemExit("L45 %s %s/%s: %s" % (level, x["label"], y["label"], problems))
    ns = {"x_s1": qx[slots_x.index("x_s1")], "x_s2": qx[slots_x.index("x_s2")]}
    if ctarget == "x":
        ax = "'%s' picks %s, so the %s value of the %s applies; the change moved it, so x_new is expected and x is stale." % (ctx_x, tx, tx, x["label"])
    else:
        ax = "'%s' picks %s, so the %s value of the %s applies; the change hit %s only, so x is expected and there is no stale value." % (ctx_x, tx, tx, x["label"], ns[ctarget])
    return {
        "id": "%s-%s-%03d" % (level, pool, idx), "level": level, "pool": pool, "group": x["g"],
        "facts": {"x": {"label": x["label"], "kind": x["kind"]}, "y": {"label": y["label"], "kind": y["kind"]},
                  "z": {"label": z["label"], "kind": z["kind"]}},
        "siblings": {"x": qx, "y": qy},
        "context": {"x": tx, "y": ty, "t": True},
        "context_text": {"x": ctx_x, "y": ctx_y, "t": ctx_t},
        "change_text": chs, "change_target": ctarget,
        "learn": learn, "change": change, "need_x": nx, "need_t": nt, "need_y": ny,
        "answers": {"x": ax,
                    "y": "'%s' picks %s, so the %s value of the %s applies, and it never changed." % (ctx_y, ty, ty, y["label"]),
                    "t": "'%s' names {t_entity}, the only service being taken over, so its value of the family applies." % ctx_t},
    }


def balanced(n, k):
    v = [i % k for i in range(n)]
    R.shuffle(v)
    return v


def main(out):
    rows = []
    for level in ("L2", "L3"):
        picks = pick_l23()
        for i, (g, x, y, z) in enumerate(picks):
            pool = "dev" if i < 30 else "reserve"
            rows.append(build_l23(level, g, x, y, z, pool, (i % 30) + 1))
    for level in ("L4", "L5"):
        for pool, pairs in pick_l45(level):
            xp = balanced(30, 3); yp = balanced(30, 3)
            non = ["x_s1", "x_s2"] * 8
            R.shuffle(non)
            ct = ["x"] * 15 + non[:15]
            R.shuffle(ct)
            for i, (x, y) in enumerate(pairs):
                rows.append(build_l45(level, pool, i + 1, x, y, xp[i], yp[i], ct[i]))
    with open(out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(len(rows))


if __name__ == "__main__":
    main(sys.argv[1])
