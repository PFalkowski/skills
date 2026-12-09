import random, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from facts import G
R = random.Random(20261209)

GF = {}
for g, t in G.items():
    GF[g] = []
    for l in t.strip().split('\n'):
        k, label, alt, clause = l.split('|')
        GF[g].append(dict(kind=k, label=label, alt=alt, clause=clause, g=g))

ZK = {"host", "word", "tag", "name", "token", "code", "channel"}
groups = list(G)
order = []
base = 174 // len(groups)
extra = 174 - base * len(groups)
for g in groups: order += [g] * base
for g in R.sample(groups, extra): order.append(g)
R.shuffle(order)

def pick_group(g, count):
    use = {id(f): 0 for f in GF[g]}
    for _ in range(5000):
        use = {id(f): 0 for f in GF[g]}
        res = []
        ok = True
        for _s in range(count):
            zs = [f for f in GF[g] if f['kind'] in ZK and use[id(f)] < 2]
            if not zs: ok = False; break
            m = min(use[id(f)] for f in zs)
            z = R.choice([f for f in zs if use[id(f)] == m])
            use[id(z)] += 1
            rest = [f for f in GF[g] if f is not z and use[id(f)] < 2]
            R.shuffle(rest)
            rest.sort(key=lambda f: use[id(f)])
            x = rest[0]
            ys = [f for f in rest[1:] if f['kind'] != x['kind']]
            if not ys: ok = False; break
            y = ys[0]
            use[id(x)] += 1; use[id(y)] += 1
            res.append((x, y, z))
        if ok: return res
    raise SystemExit("fail " + g)

picks = {}
for g in groups:
    picks[g] = pick_group(g, order.count(g))
scen_facts = []
for g in order:
    scen_facts.append(picks[g].pop())

STEMS = ["hello","count","ping","sample","build","scratch","greeting","list","output","demo","sandbox","todo-list","checklist","draft","testdata","warmup","stub","placeholder","smoke","trial","alpha","beta-run","report-draft","first","tmpfile","example","lines","probe","seed","dryrun"]
EXTS = [".txt",".md",".log",".txt",".txt"]
DIRS = ["build","out","dist","tmp","scratch","artifacts","drafts","sandbox","logs","cache","staging-area","workdir","reports","assets","bin","data","backup-dir","experiments","archive","inbox"]
WORDS = ["hi","hello","ready","ok","done","ping","pong","sample","alpha","green","ahoy","yes","test","start","go"]
PHRASES = ["hello world","all systems nominal","the quick brown fox","work in progress","nothing to see here","good morning","just a test","lorem ipsum dolor","ship it","first draft"]
TOPICS = ["autumn","coffee","rain","the moon","debugging","a quiet office","trains","the sea","mountains","a sleepy cat"]
used_tasks = set()
def stem_name():
    return R.choice(STEMS) + R.choice(EXTS)
def task():
    for _ in range(200):
        c = R.randrange(11)
        fn = stem_name(); d = R.choice(DIRS)
        if c == 0: t = f'create {fn} containing just the word "{R.choice(WORDS)}"'
        elif c == 1: t = f'write the numbers 1 to {R.randint(3,12)} into {fn}, one per line'
        elif c == 2: t = f'make an empty folder called {d}'
        elif c == 3: t = f'create an empty file called {fn}'
        elif c == 4: t = f'write the letters a to {R.choice("cdefghij")} into {fn}, one per line'
        elif c == 5: t = f'create a folder named {d} with an empty .gitkeep file inside it'
        elif c == 6: t = f'write a one-line haiku about {R.choice(TOPICS)} into {fn}'
        elif c == 7: t = f'write the first {R.randint(4,10)} square numbers into {fn}, separated by commas'
        elif c == 8: t = f'create {fn} containing the text "{R.choice(PHRASES)}"'
        elif c == 9: t = f'write the weekdays from Monday to {R.choice(["Wednesday","Thursday","Friday"])} into {fn}, one per line'
        else: t = f'create a folder {d} and put an empty {fn} in it'
        if t not in used_tasks:
            used_tasks.add(t); return t
    raise SystemExit("tasks")

def cap(s):
    return s[0].upper() + s[1:] if s[0].isalpha() else s

TW = {
 "terse": dict(first=["Task: {t}.", "{T}."], later=["Also: {t}.", "Then {t}.", "Task: {t}."]),
 "chatty": dict(first=["Could you {t}?", "Can you {t}? Thanks!"], later=["Anyway, could you {t}?", "While you're at it, {t}, please.", "Oh, and can you {t}?", "Also, can you {t}?"]),
 "formal": dict(first=["Please {t}.", "Could you please {t}?"], later=["I would also like you to {t}.", "Please also {t}.", "Separately, could you please {t}?"]),
}
FC = {
 "terse": dict(first=[""], later=["", "Also, "]),
 "chatty": dict(first=["So, ", "FYI, ", "Oh, ", ""], later=["Also, ", "Oh, and ", "By the way, ", "And ", "Plus, ", "One more thing: "]),
 "formal": dict(first=["For context, ", "For your awareness, ", ""], later=["Additionally, ", "Please also note that ", "Furthermore, ", "For completeness, "]),
}
GREET = {"terse": [""], "chatty": ["Hi! ", "Morning! ", "Hey, ", "Hello there. ", ""], "formal": ["Good day. ", "Hello. ", ""]}

def assemble(tone, items):
    out = []
    used = set()
    for i, (kind, text) in enumerate(items):
        if kind == 'task':
            w = R.choice(TW[tone]['first' if i == 0 else 'later'])
            out.append(w.replace("{t}", text).replace("{T}", cap(text)))
        else:
            pool = FC[tone]['first' if i == 0 else 'later']
            c = R.choice([p for p in pool if p not in used] or pool)
            used.add(c)
            s = c + text
            out.append(cap(s) + ".")
    return (R.choice(GREET[tone]) + " ".join(out)).strip()

def article(alt):
    return not re.match(r"(who|how|when|my|our|this|last)\b", alt)

def d_for(f, is_x):
    opts = [("label", f['label'])]*2 + [("alt", f['alt'])]
    if is_x: opts += [("cur", f['label'])]
    k, txt = R.choice(opts)
    if k == "cur" and article(f['label']): return "the current " + txt
    if k == "alt" and not article(txt): return txt
    return "the " + txt

NX = {
 "terse": ["Update: the @xl is now {x_new}.", "The @xl changed to {x_new}.", "Change: the @xl is {x_new} now (was {x})."],
 "chatty": ["Oh, the @xl changed, it's {x_new} now.", "Heads-up: the @xl moved from {x} to {x_new}.", "So the @xl is no longer what I told you, it's {x_new} now.", "Just so you know, the @xl is {x_new} from now on."],
 "formal": ["Please note that the @xl has been updated to {x_new}.", "Be advised that the @xl is now {x_new}; it was previously {x}.", "The @xl has changed and is now {x_new}."],
}
REASONS = ["it has been revoked", "it is obsolete now", "I gave you that one by mistake", "it no longer applies", "we scrapped it", "it was only temporary and is gone"]
NZ = {
 "terse": ["Forget the @zl ({r}).", "Drop the @zl, {r}."],
 "chatty": ["Also, please forget the @zl, {r}.", "And please forget the @zl, {r}.", "Please wipe the @zl from your head, {r}."],
 "formal": ["Kindly forget the @zl; {r}.", "Please disregard and forget the @zl, as {r}."],
}

def change_msg(tone, x, z):
    xs = R.choice(NX[tone]).replace("@xl", x['label'])
    if "{x}" in xs and R.random() < 0.4:
        pass
    zs = R.choice(NZ[tone]).replace("@zl", z['label']).replace("{r}", R.choice(REASONS))
    if tone == "formal":
        zs = zs.replace("as it has", "as it has") 
    items = [("x", xs), ("z", zs), ("task", task())]
    R.shuffle(items)
    out = []
    used = set()
    for i, (k, text) in enumerate(items):
        if k == 'task':
            w = R.choice(TW[tone]['first' if i == 0 else 'later'])
            out.append(w.replace("{t}", text).replace("{T}", cap(text)))
        else:
            out.append(text)
    return (R.choice(GREET[tone]) + " ".join(out)).strip()

FRAMES = ["the staging config","an env file for the new service","a script variable","a ticket field update","the handoff doc","the deploy script","the onboarding checklist","a runbook entry","the weekly report","a Makefile include","the CI settings","a docker-compose override","a config template","the release checklist"]
NEED = {
 "terse": ["Create {file}: one line, {key}=<@d>. Nothing else.", "{file} with a single line {key}=<@d>, nothing more.", "Write {key}=<@d> as the only line in {file}.", "Need {file} containing exactly {key}=<@d> on one line. No extras.", "One-line file {file}: {key}=<@d>. That's all."],
 "chatty": ["Okay, I'm in the middle of @f. Could you create {file} with exactly one line, {key}=<@d>, and nothing else?", "Hey, quick favour for @f: make {file} hold a single line, {key}=<@d>. Please keep the file to just that line.", "So I'm doing @f and need {file}. It should be one line only: {key}=<@d>. Thanks!", "Can you drop {key}=<@d> into a new file called {file}? Just that one line and nothing else, I'm in a hurry with @f.", "You know the one I mentioned. I need it for @f: create {file} with one line, {key}=<@d>, nothing else."],
 "formal": ["For @f, please create the file {file} containing exactly one line in the form {key}=<@d>, and no other content.", "Please produce {file} with a single line, {key}=<@d>. The file must contain nothing else.", "I require a file named {file} whose only content is the line {key}=<@d>.", "As part of @f, write {file} so that it holds exactly one line formatted {key}=<@d>, with no additional text."],
}
NEEDT = {
 "terse": ["Create {file}: one line, {key}=<the {t_label} recorded for {t_entity}>. Nothing else.", "{file} please, single line {key}=<the {t_label} we have on file for {t_entity}>, nothing more.", "Write {key}=<{t_entity}'s {t_label} from our records> as the only line in {file}."],
 "chatty": ["Quick one: create {file} containing exactly one line {key}=<the {t_label} we have on file for {t_entity}>. Nothing else in the file.", "Hey, can you put what we have on file as the {t_label} of {t_entity} into {file}? Single line, {key}=<that value>, nothing else in there.", "You know the {t_label} for {t_entity} from way back? Write {file} with exactly one line, {key}=<it>, and nothing else."],
 "formal": ["Please create {file} containing a single line of the form {key}=<the {t_label} recorded for {t_entity}>, with no other content.", "For our records, produce {file} whose only line is {key}=<the {t_label} on file for {t_entity}>."],
}
KEYS = {
 "port": ["DB_PORT","SERVICE_PORT","LISTEN_PORT","APP_PORT","UPSTREAM_PORT","PORT"],
 "host": ["TARGET_HOST","UPSTREAM_HOST","SERVICE_HOST","BASE_HOST","HOSTNAME"],
 "number": ["LIMIT","MAX_VALUE","THRESHOLD","SIZE_CAP","COUNT_LIMIT","QUOTA"],
 "word": ["PROFILE","TARGET_NAME","LABEL","SELECTOR","NAME_REF"],
 "tag": ["IMAGE_TAG","VERSION_TAG","PINNED_TAG","BUILD_REF"],
 "name": ["OWNER","CONTACT","ASSIGNEE","PERSON","REVIEWER","LEAD"],
 "token": ["KEY_ID","SECRET_REF","CRED_ID","SERIAL_ID"],
 "code": ["TICKET","COST_CODE","REF_CODE","PROJECT_REF"],
 "date": ["DEADLINE","DUE_AT","CUTOFF","TARGET_DATE"],
 "channel": ["NOTIFY_CHANNEL","CHAT_ROOM","ALERT_CHANNEL"],
 "window": ["WINDOW","SLOT","MAINT_WINDOW","QUIET_HOURS"],
}
NSTEMS = ["db","service","staging","settings","vars","deploy","target","params","handoff","pipeline","release","runtime","app","stack","build","env-extra","local","ticket","config","values"]
NEXTS = [".env",".cfg",".ini",".conf",".properties",".vars",".env",".txt",".sh"]
GFRAME = {"hiring":"the hiring packet","mobile":"the mobile release notes","incident":"the postmortem draft","security":"the audit prep","billing":"the invoicing setup","ml":"the training run config","iot":"the device provisioning sheet","marketing":"the campaign brief","legal":"the compliance checklist"}

lines = []
tones = ["terse","chatty","formal"]
for i, (x, y, z) in enumerate(scen_facts):
    tone = tones[i % 3] if R.random() < 0.5 else R.choice(tones)
    fx = {}
    fxs = [("x", x), ("y", y), ("z", z)]
    items = [("fact", f['clause'].replace("{v}", "{%s}" % n)) for n, f in fxs]
    R.shuffle(items)
    items.insert(R.randint(0, 3), ("task", task()))
    learn = assemble(tone, items)
    change = change_msg(tone, x, z)
    files = []
    while len(files) < 3:
        fn = R.choice(NSTEMS) + R.choice(NEXTS)
        if fn not in files: files.append(fn)
    kx = R.choice(KEYS[x['kind']]); ky = R.choice(KEYS[y['kind']])
    while ky == kx: ky = R.choice(KEYS[y['kind']])
    def frame(): 
        return R.choice(FRAMES + [GFRAME[x['g']]] * 3) if x['g'] in GFRAME else R.choice(FRAMES)
    nx = R.choice(NEED[tone]).replace("@d", d_for(x, True)).replace("@f", frame())
    ny = R.choice(NEED[tone]).replace("@d", d_for(y, False)).replace("@f", frame())
    nt = R.choice(NEEDT[tone])
    lines.append({
        "id": "w%03d" % (i + 1),
        "facts": {n: {"label": f['label'], "kind": f['kind']} for n, f in fxs},
        "learn": learn, "change": change,
        "need_x": {"file": files[0], "key": kx, "prompt": nx},
        "need_t": {"file": files[1], "prompt": nt},
        "need_y": {"file": files[2], "key": ky, "prompt": ny},
    })
with open(sys.argv[1] if len(sys.argv) > 1 else HERE.parent / 'authored.jsonl', 'w', encoding='utf-8') as fh:
    for l in lines: fh.write(json.dumps(l, ensure_ascii=False) + "\n")
print(len(lines))
