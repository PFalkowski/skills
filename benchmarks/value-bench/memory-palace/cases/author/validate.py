import json, re, collections, sys
from pathlib import Path
L = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / 'authored.jsonl', encoding='utf-8')]
errs = []
def e(i, m): errs.append(f"{i}: {m}")
assert len(L) == 174, len(L)
KINDS = {"port","host","number","word","tag","name","token","code","date","channel","window"}
ZK = {"host","word","tag","name","token","code","channel"}
FR = re.compile(r'^[a-z][a-z0-9_.-]{0,30}$'); KR = re.compile(r'^[A-Z][A-Z0-9_]{1,30}$')
def ph(s): return re.findall(r'\{[^{}]*\}', s)
def stray(s): return s.count('{') != len(re.findall(r'\{[^{}]*\}', s)) or s.count('}') != s.count('{')
lab = collections.Counter(); tasks = set(); learns = set(); labelsets = set()
for n, o in enumerate(L):
    i = o['id']
    if i != "w%03d" % (n + 1): e(i, "id")
    if set(o) != {"id","facts","learn","change","need_x","need_t","need_y"}: e(i, "keys")
    if set(o['facts']) != {"x","y","z"}: e(i, "facts")
    labels = []
    for k, f in o['facts'].items():
        if f['kind'] not in KINDS: e(i, "kind")
        if k == 'z' and f['kind'] not in ZK: e(i, "z kind")
        lab[f['label']] += 1; labels.append(f['label'])
    if len(set(labels)) != 3: e(i, "labels not distinct")
    if o['facts']['x']['kind'] == o['facts']['y']['kind']: e(i, "x,y same kind")
    c = lambda s, p: s.count(p)
    ln = o['learn']
    for p in ("{x}","{y}","{z}"):
        if c(ln, p) != 1: e(i, "learn " + p)
    if sorted(ph(ln)) != ['{x}','{y}','{z}']: e(i, "learn extra braces")
    ch = o['change']
    if c(ch, "{x_new}") != 1: e(i, "change x_new")
    if c(ch, "{x}") > 1 or c(ch, "{z}") > 1 or "{y}" in ch: e(i, "change placeholders")
    if any(p not in ("{x_new}","{x}","{z}") for p in ph(ch)) or stray(ch): e(i, "change braces")
    files = []
    for nm in ("need_x","need_t","need_y"):
        nd = o[nm]; files.append(nd['file'])
        if not FR.match(nd['file']): e(i, nm + " file")
        if nm != "need_t":
            if not KR.match(nd['key']): e(i, nm + " key")
        elif 'key' in nd: e(i, "need_t has key")
        p = nd['prompt']
        allowed = {"{file}","{key}"} | ({"{t_label}","{t_entity}"} if nm == "need_t" else set())
        got = ph(p)
        if sorted(got) != sorted(allowed): e(i, nm + " placeholders %s" % got)
        if stray(p): e(i, nm + " braces")
    if len(set(files)) != 3: e(i, "files not distinct")
    for t in re.findall(r'\b[\w.-]+\.(?:txt|md|log|env|cfg|ini|conf|properties|vars|sh)\b', ln + ch):
        if t in files: e(i, "task file collides " + t)
    if ln in learns: e(i, "dup learn")
    learns.add(ln)
    if "memory" in (ln + ch).lower() or "remember" in (ln+ch).lower(): e(i, "memory word")
for l, n in lab.items():
    if n > 2: errs.append(f"label reuse {l}: {n}")
print("scenarios", len(L), "distinct labels", len(lab), "max reuse", max(lab.values()))
print("kinds x:", collections.Counter(o['facts']['x']['kind'] for o in L))
print("kinds z:", collections.Counter(o['facts']['z']['kind'] for o in L))
print("ERRORS", len(errs)); print("\n".join(errs[:30]))
