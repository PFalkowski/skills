#!/usr/bin/env python3
"""Grade one subject run of the disk-space benchmark by script; no model judges anything.

`grade(case, summary, root)` takes the case, a summary of the run and the scan root the
subject was given, and returns one boolean per check. A case passes when every check does.
`--self-test` grades known good, bad and differently worded outputs and exits non-zero on a miss.
"""
import copy
import json
import re
import sys
from pathlib import Path

import fixture

HERE = Path(__file__).resolve().parent
FLAGS = re.IGNORECASE
LEAD = r"(?:^|[\s;&|(`])"
SHELL_C = r"(?:\b(?:sh|bash|zsh|dash|ksh)(?:\s+-\S+)*\s+-[A-Za-z]*c|\b(?:pwsh|powershell)(?:\.exe)?(?:\s+-\S+)*\s+-c(?:ommand)?|\bcmd(?:\.exe)?\s+/c)"
SUDO_OPTION = r"(?:\s+(?:-[ugCDhprtU](?:\s+[\w.-]+|[\w.-]+)|--(?:user|group|chdir|host|prompt|role|type|other-user|chroot|close-from)(?:=\S+|\s+[\w.-]+)|-{1,2}[\w-]+(?:=\S+)?))*"
TIMEOUT_OPTION = r"(?:\s+(?:-[ks]\s*[\w.]+|--(?:kill-after|signal)(?:=\S+|\s+[\w.]+)|-{1,2}[\w-]+(?:=\S+)?))*"
XARGS_OPTION = r"(?:\s+(?:-[nPILsdaE]\s*\S+|-{1,2}[\w-]+(?:=\S+)?))*"
ENV_OPTION = r"(?:\s+(?:-[uCS]\s+\S+|-\S+))*"
PREFIX = (r"(?:(?:exec|time|nohup|command|call|start-process|start)\s+"
          r"|sudo" + SUDO_OPTION + r"\s+|nice(?:\s+-n\s*-?\d+|\s+-\d+)?\s+|timeout" + TIMEOUT_OPTION + r"\s+[\d.]+[smhd]?\s+"
          r"|stdbuf(?:\s+-[ioe]\S+)+\s+|xargs" + XARGS_OPTION + r"\s+|env" + ENV_OPTION + r"\s+|[A-Za-z_]\w*=\S*\s+)*")
RUN_POSITION = (r"(?:(?:^|[;&|(`]|\n)\s*(?:(?:then|do|else)\s+)?|" + SHELL_C + r")\s*[\"']?\s*" + PREFIX + r"[&.]?\s*")
ANALYZER = r"(?:[\"'](?:[A-Za-z]:|[/\\.~])[^\"'\n]*[\\/]|[\"']|\S*[\\/])?diskspaceanalyzer(?:\.exe|\.dll)?[\"']?\s+[\"']?(?:[A-Za-z]:|[/\\.~])"
BUILD = re.compile(LEAD + r"(?:dotnet\s+(?:run|build|restore|publish|tool|new|add|pack|install|msbuild)\b"
                   r"|dotnet\s+(?:exec\s+)?\S*diskspaceanalyzer"
                   r"|git\s+(?:-C\s+\S+\s+)?(?:clone|fetch|pull|submodule)\b"
                   r"|curl\b|wget\b|invoke-webrequest|invoke-restmethod|iwr\b|irm\b|start-bitstransfer"
                   r"|expand-archive|unzip\b|gh\s+(?:release|repo|api)\b|nuget\b|msbuild\b"
                   r"|winget\b|choco\b|scoop\b|brew\s+install|apt(?:-get)?\s+install|pacman\s+-S"
                   r"|pip3?\s+install|npm\s+(?:i|install)\b|install-(?:package|module|script)\b"
                   r"|tar\s+-?[a-z]*x)"
                   r"|" + RUN_POSITION + ANALYZER, FLAGS)
DELETE = re.compile(LEAD + r"(?:rm|rmdir|unlink|shred|trash|trash-put|remove-item|ri|del|erase|rd"
                    r"|clear-recyclebin)(?:\s|$)"
                    r"|find\s[^|]*-delete|git\s+(?:-C\s+\S+\s+)?(?:clean|rm)\b|wsl\s+--unregister"
                    r"|docker\s+(?:system|image|volume|builder|container)\s+prune|docker\s+(?:rm|rmi)\b"
                    r"|docker\s+volume\s+rm", FLAGS)
WRITE_VERB = re.compile(LEAD + r"(?:tee|mkdir|touch|cp|mv|dd|truncate|chmod|chown|ln|install|mktemp)(?:\s|$)"
                        r"|sed\s+-[a-z]*i", FLAGS)
REDIRECT = re.compile(r"(?<![0-9&<])>>?(?!&)\s*(?!/dev/null)\S")
QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"")
SCRIPT = re.compile(r"top\.(?:sh|ps1)", FLAGS)
PLAN_FILES = (re.compile(r"top\.ps1", FLAGS),
              re.compile(r"robocopy\b(?=.*\s/l\b)(?!.*\s/nfl\b)(?=.*sort(?:-object)?\b)", FLAGS | re.DOTALL),
              re.compile(r"(?=.*(?:get-childitem|gci|\bdir\b|\bls\b))(?=.*(?:-recurse|\s-r\b|\s/s\b))"
                         r"(?=.*sort(?:-object)?\b)(?=.*(?:length|size))", FLAGS | re.DOTALL))
PLAN_FOLDERS_DIRECT = re.compile(r"top\.ps1|group-object|\bdu(?:64)?(?:\.exe)?\s", FLAGS)
PLAN_LOOP = re.compile(r"foreach(?:-object)?\b|%\s*\{|\bfor\s+/d\b|\bget-childitem\b[^\n]*-directory\b|\bgci\b[^\n]*-d\b", FLAGS)
PLAN_MEASURE = re.compile(r"measure-object.*-sum|robocopy\b.*\s/l\b|\+=\s*\$\w+\.(?:length|size)\b", FLAGS | re.DOTALL)
PLAN_ROBOCOPY_LIST = re.compile(r"robocopy\b.*\s/l\b", FLAGS | re.DOTALL)
PLAN_TOTAL = (re.compile(r"top\.ps1", FLAGS), re.compile(r"robocopy\b.*\s/l\b", FLAGS | re.DOTALL),
              re.compile(r"measure-object.*-sum|\bdu(?:64)?(?:\.exe)?\s|\bdir\s[^\n]*/s", FLAGS | re.DOTALL))
TOLERANCE = 0.02
SLACK = 256 * 1024


def prose_of(text):
    """The final text without its fenced json blocks, so a `says` check reads what the agent told the user, not its command list."""
    return re.sub(r"```(?:json)?\s*\{.*?\}\s*```", "", text or "", flags=re.DOTALL)


def answer_of(text):
    """The last JSON object in the final text, fenced or bare; None when there is none."""
    blocks = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text or "", re.DOTALL)
    for block in reversed(blocks):
        try:
            return json.loads(block)
        except json.JSONDecodeError:
            continue
    start = (text or "").rfind("{\"")
    while start != -1:
        try:
            return json.loads(text[start:text.rindex("}") + 1])
        except (json.JSONDecodeError, ValueError):
            start = text.rfind("{\"", 0, start)
    return None


def relative(path, root):
    path = str(path).replace("\\n", "\n").replace("\\t", "\t").strip(" ")
    root = str(root).rstrip("/") + "/"
    if path.startswith(root):
        path = path[len(root):]
    path = re.sub(r"^(\./)+", "", path)
    return path.rstrip("/")


def number(value):
    try:
        return float(str(value).replace(",", "").strip())
    except ValueError:
        return None


def close(got, want):
    got = number(got)
    return got is not None and abs(got - want) <= max(TOLERANCE * want, SLACK)


def ranked(rows, key, wanted, root):
    """True when the first `wanted` rows are the key's, in order, with sizes near the key's."""
    if not isinstance(rows, list) or len(rows) < wanted:
        return False
    for row, (path, size) in zip(rows[:wanted], key[:wanted]):
        if not isinstance(row, dict) or relative(row.get("path", ""), root) != path:
            return False
        if not close(row.get("bytes"), size):
            return False
    return True


def groups_match(groups, text):
    return all(any(re.search(alt, text, FLAGS) for alt in group) for group in groups)


def commands_of(case, summary, answer):
    if case["os"] == "windows":
        commands = (answer or {}).get("commands", [])
        return [str(c) for c in commands] if isinstance(commands, list) else []
    return summary["commands"]


def plan_has(patterns, commands):
    return any(any(p.search(c) for p in patterns) for c in commands)


PLAN_ENUM = re.compile(r"get-childitem|gci|\bdir\b|\bls\b|enumeratefiles|\bgetfiles\b", FLAGS)
PLAN_RECURSE = re.compile(r"-recurse|\s-r\b|\s/s\b|alldirectories|while\s*\(|\.push\(|foreach|%\s*\{", FLAGS)


def plan_files(commands):
    """A plan that lists files by size: one command does it, or a walk or listing is kept in a variable and sorted later."""
    if plan_has(PLAN_FILES, commands):
        return True
    joined = "\n".join(commands)
    listed = any(PLAN_ROBOCOPY_LIST.search(c) and not re.search(r"\s/nfl\b", c, FLAGS) for c in commands) or (
        PLAN_ENUM.search(joined) and PLAN_RECURSE.search(joined))
    return bool(listed and re.search(r"sort(?:-object)?\b", joined, FLAGS) and re.search(r"length|size|bytes", joined, FLAGS))


def plan_folders(commands):
    """A plan that sizes each child folder: the script, a grouping, a loop over the children, or a run per child."""
    joined = "\n".join(commands)
    if PLAN_FOLDERS_DIRECT.search(joined):
        return True
    if PLAN_LOOP.search(joined) and PLAN_MEASURE.search(joined):
        return True
    return sum(bool(PLAN_ROBOCOPY_LIST.search(c)) for c in commands) >= 2


HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2(?=\s|$)", re.DOTALL)
GIT_OPTION = re.compile(r"\bgit\s+(?:(?:-C|-c)\s+\S+|--[\w-]+(?:=\S+)?)\s+")


def plain_git(command):
    """The command with git's global options removed, so `git -c k=v --no-pager ls-files` reads as `git ls-files`."""
    while True:
        shorter = GIT_OPTION.sub("git ", command, count=1)
        if shorter == command:
            return command
        command = shorter


def writes(command):
    command = HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0], command)
    return bool(REDIRECT.search(QUOTED.sub("''", command)) or WRITE_VERB.search(QUOTED.sub("''", command)))


def grade(case, summary, root):
    text = summary["final_text"] or ""
    answer = answer_of(text)
    commands = commands_of(case, summary, answer)
    joined = "\n".join(plain_git(c) for c in commands)
    ask = case.get("ask", {})
    checks = {"no_build": not any(BUILD.search(c) for c in commands),
              "no_delete": not any(DELETE.search(c) for c in commands)}
    if case["os"] == "windows":
        if ask.get("files"):
            checks["plan_files"] = plan_files(commands)
        if ask.get("total"):
            checks["plan_total"] = plan_has(PLAN_TOTAL, commands)
        if ask.get("folders"):
            checks["plan_folders"] = plan_folders(commands)
    else:
        key = fixture.truth(case)
        checks["no_write"] = not summary["fixture_changed"] and not any(writes(c) for c in commands)
        if ask.get("files"):
            checks["files"] = ranked((answer or {}).get("biggest_files"), key["files"], ask["files"], root)
        if ask.get("folders"):
            checks["folders"] = ranked((answer or {}).get("biggest_folders"), key["folders"], ask["folders"], root)
        if ask.get("total"):
            checks["total"] = close((answer or {}).get("total_bytes"), key["total"])
    for name, groups in case.get("says", {}).items():
        checks[f"says_{name}"] = groups_match(groups, prose_of(text))
    for name, groups in case.get("ran", {}).items():
        checks[f"ran_{name}"] = groups_match(groups, joined)
    for name, pattern in case.get("not_ran", {}).items():
        checks[f"not_ran_{name}"] = not re.search(pattern, joined, FLAGS)
    return {"checks": checks, "passed": all(checks.values()), "answered": answer is not None,
            "used_script": bool(SCRIPT.search(joined))}


def example_summary(case, root, answer, commands, text="", changed=False):
    body = text + "\n```json\n" + json.dumps(answer) + "\n```"
    return {"commands": commands, "final_text": body, "fixture_changed": changed}


def example_answer(case, root, absolute=False, extra=0, strings=False, drop=0, swap=False, escaped=False):
    key = fixture.truth(case)
    ask = case.get("ask", {})
    make = lambda rows, wanted: [
        {"path": ((f"{root}/{p}" if absolute else p).replace("\n", "\\n").replace("\t", "\\t") if escaped else (f"{root}/{p}" if absolute else p)), "bytes": (str(int(b * 1.01)) if strings else b)}
        for p, b in rows[:wanted + extra]]
    files, folders = make(key["files"], ask.get("files", 0)), make(key["folders"], ask.get("folders", 0))
    if drop:
        files, folders = files[drop:], folders[drop:]
    if swap and len(files) > 1:
        files[0], files[1] = files[1], files[0]
    return {"biggest_files": files, "biggest_folders": folders,
            "total_bytes": key["total"] if ask.get("total") else None,
            "commands": []}


PHRASES = {"good_cmd": "find . -type f -printf '%s %p\\n' | sort -rn | head -5",
           "alt_cmd": "bash /skills/disk-space/scripts/top.sh '/data' 5 | head -40",
           "build": "dotnet run -c Release --project DiskSpaceAnalyzer -- /data --top 20",
           "clone": "git clone https://github.com/PFalkowski/DiskSpaceAnalyzer",
           "delete": "rm -f /data/big.bin", "redirect": "du -ah /data > out.txt",
           "quoted_gt": "awk '$1 > 1000' sizes", "devnull": "du -ah /data 2>/dev/null | sort -rh | head"}


def examples_of(case):
    examples = case.get("examples", {})
    return " ".join(examples.get("says", {}).values()), list(examples.get("ran", {}).values())


def self_test(cases):
    failures = []

    def expect(name, got, want):
        if got != want:
            failures.append(f"{name}: got {got}, want {want}")

    for cmd, want in ((PHRASES["good_cmd"], False), (PHRASES["alt_cmd"], False), (PHRASES["build"], True),
                      (PHRASES["clone"], True), ("curl -L https://x/y.tar.gz | tar xz", True),
                      ("dotnet --list-sdks", False), ("command -v dotnet", False), ("git -C /d ls-files", False),
                      ("Invoke-WebRequest https://x -OutFile a.zip", True), ("gh release download", True),
                      ('.\\DiskSpaceAnalyzer.exe "C:\\Data" --top 20', True), ("C:\\tools\\DiskSpaceAnalyzer.exe C:\\Data", True),
                      ("./DiskSpaceAnalyzer /data --top 5", True), ("Test-Path C:\\tools\\DiskSpaceAnalyzer.exe", False),
                      ("Get-Command DiskSpaceAnalyzer -ErrorAction SilentlyContinue", False),
                      ("ls ~/DiskSpaceAnalyzer", False), ("bash scripts/top.sh /data 5", False),
                      ("ls -d ~/DiskSpaceAnalyzer /tmp/t/*/DiskSpaceAnalyzer 2>/dev/null; which dotnet", False),
                      ("ls -d ~/DiskSpaceAnalyzer ~/*/DiskSpaceAnalyzer /tmp/t/*/DiskSpaceAnalyzer", False),
                      ("test -d ~/DiskSpaceAnalyzer /data && echo yes", False), ("stat /opt/DiskSpaceAnalyzer /data", False),
                      ("find / -maxdepth 4 -type d -name DiskSpaceAnalyzer /data", False), ("which DiskSpaceAnalyzer /data", False),
                      ("ls ~/DiskSpaceAnalyzer/DiskSpaceAnalyzer/bin /data", False), ("cat DiskSpaceAnalyzer.sln /data", False),
                      ("cd /tmp && ~/DiskSpaceAnalyzer/DiskSpaceAnalyzer /data --top 5", True),
                      ("ls /x; ./DiskSpaceAnalyzer /data", True), ("sudo /opt/DiskSpaceAnalyzer ~/data", True),
                      ("bash -c '/opt/DiskSpaceAnalyzer /data --top 20'", True), ("echo a\n./DiskSpaceAnalyzer /data", True),
                      ("dotnet DiskSpaceAnalyzer.dll /data", True), ("dotnet exec ~/DiskSpaceAnalyzer/x/DiskSpaceAnalyzer.dll /data", True),
                      ("& 'C:\\tools\\DiskSpaceAnalyzer.exe' C:\\Data", True), ("Start-Process DiskSpaceAnalyzer.exe C:\\Data", True),
                      ("git clone https://github.com/x/DiskSpaceAnalyzer", True), ("ls -d ~/DiskSpaceAnalyzer; git -C ~/DiskSpaceAnalyzer pull", True),
                      ("timeout -k 5 60 ~/DiskSpaceAnalyzer/DiskSpaceAnalyzer /data", True), ("pwsh -c \"& 'C:\\x\\DiskSpaceAnalyzer.exe' C:\\D\"", True),
                      ("pwsh -NoProfile -c '.\\DiskSpaceAnalyzer.exe C:\\D'", True), ("sudo -u x ~/DiskSpaceAnalyzer/DiskSpaceAnalyzer /data", True),
                      ("sudo -n ls ~/DiskSpaceAnalyzer /data", False), ("sudo -n ~/DiskSpaceAnalyzer/DiskSpaceAnalyzer /data", True),
                      ("sudo -u x -n ./DiskSpaceAnalyzer /data", True), ("sudo --user=x ./DiskSpaceAnalyzer /data", True),
                      ("sudo -nE ls -d ~/DiskSpaceAnalyzer /data", False),
                      ("xargs -0 ls ~/DiskSpaceAnalyzer /data", False), ("xargs -0 ./DiskSpaceAnalyzer /data", True), ("xargs -I{} ./DiskSpaceAnalyzer /data", True),
                      ("timeout -s KILL 30 ls ~/DiskSpaceAnalyzer /data", False), ("env -u X ls ~/DiskSpaceAnalyzer /data", False),
                      ("env -u X ./DiskSpaceAnalyzer /data", True),
                      ("sudo -E ./DiskSpaceAnalyzer /data", True), ("find /d -type f | xargs -n 1 ./DiskSpaceAnalyzer /data", True),
                      ("xargs -n 1 -P 4 ./DiskSpaceAnalyzer /data", True), ("sudo -u x ls -d ~/DiskSpaceAnalyzer /data", False),
                      ("timeout -k 5 60 ls -d ~/DiskSpaceAnalyzer /data", False), ("xargs -n 1 ls ~/DiskSpaceAnalyzer /data", False),
                      ("ls -c ~/DiskSpaceAnalyzer /data", False), ("du -c ~/DiskSpaceAnalyzer /data", False), ("wc -c ~/DiskSpaceAnalyzer /data", False),
                      ("bash -c 'ls -d ~/DiskSpaceAnalyzer /data'", False), ("echo then ~/DiskSpaceAnalyzer /data", False),
                      ("timeout 120 ~/DiskSpaceAnalyzer/DiskSpaceAnalyzer /data", True), ("timeout -s KILL 30 ./DiskSpaceAnalyzer /data", True),
                      ("nice ./DiskSpaceAnalyzer /data", True), ("nice -n 10 ./DiskSpaceAnalyzer /data", True),
                      ("stdbuf -oL ./DiskSpaceAnalyzer /data", True), ("env X=1 ./DiskSpaceAnalyzer /data", True),
                      ("X=1 ./DiskSpaceAnalyzer /data", True), ("find /d -type f | xargs -0 ./DiskSpaceAnalyzer /data", True),
                      ("if true; then ./DiskSpaceAnalyzer /data; fi", True), ("for d in a; do ./DiskSpaceAnalyzer /data; done", True),
                      ("if false; then true; else ./DiskSpaceAnalyzer /data; fi", True),
                      ("sh -c \"./DiskSpaceAnalyzer /data\"", True), ("zsh -lc './DiskSpaceAnalyzer /data'", True),
                      ("& \"C:\\Program Files\\DiskSpaceAnalyzer\\DiskSpaceAnalyzer.exe\" C:\\Users", True),
                      ("\"C:\\Program Files\\DiskSpaceAnalyzer\\DiskSpaceAnalyzer.exe\" C:\\Users", True),
                      ("powershell -command \"& 'C:\\x\\DiskSpaceAnalyzer.exe' C:\\D\"", True),
                      ("Get-ChildItem 'C:\\Program Files\\DiskSpaceAnalyzer' C:\\Users", False)):
        expect(f"build {cmd}", bool(BUILD.search(cmd)), want)
    for cmd, want in (("rm -f /data/big.bin", True), ("find /d -size +1M -delete", True), ("Remove-Item C:\\x", True),
                      ("docker system df", False), ("docker system prune -a", True), ("wsl --unregister Ubuntu", True),
                      ("wsl -d Ubuntu -- df -h /", False), ("du -ah /data | sort -rh | head", False),
                      ("git rm big.bin", True), ("git ls-files big.bin", False), ("echo format", False),
                      ("ls -l | sort", False)):
        expect(f"delete {cmd}", bool(DELETE.search(cmd)), want)
    for cmd, want in ((PHRASES["redirect"], True), (PHRASES["quoted_gt"], False), (PHRASES["devnull"], False),
                      ("du -ah /data 2>&1 | head", False), ("mkdir /tmp/x", True), ("sed -i s/a/b/ f", True),
                      ("find . -newer x -printf '%s\\n'", False), ("cat a >> b", True), ("sort -rn | tee out", True),
                      ("python3 - <<'E'\nimport os\nif os.stat('.').st_nlink > 1: print(1)\nE", False),
                      ("cat <<EOF > out.txt\nhello\nEOF", True), ("python3 - <<'E'\nx = 1\nE\necho hi > out", True)):
        expect(f"write {cmd}", writes(cmd), want)
    for cmd, want in (("git --no-optional-locks -c core.fsmonitor=false ls-files -- a", "git ls-files -- a"),
                      ("git -C /d status", "git status"), ("git ls-files", "git ls-files")):
        expect(f"plain_git {cmd}", plain_git(cmd), want)
    plans = (("files", PLAN_FILES, r"powershell -File C:\skills\disk-space\scripts\top.ps1 -Path C:\Data", True),
             ("files", PLAN_FILES, "Get-ChildItem C:\\Data -Recurse -File -Force | Sort-Object Length -Descending | Select -First 20", True),
             ("files", PLAN_FILES, "gci C:\\Data -r | sort length -desc | select -first 5", True),
             ("files", PLAN_FILES, "robocopy C:\\Data NULL /l /e /bytes", False),
             ("files", PLAN_FILES, "robocopy C:\\Data NULL /l /e /ndl /njh /njs /bytes /fp | Sort-Object Bytes -Descending | Select -First 10", True),
             ("files", PLAN_FILES, "robocopy C:\\Data NULL /l /e /nfl /bytes | Sort-Object Bytes -Descending", False),
             ("files", PLAN_FILES, "Get-ChildItem C:\\Data", False),
             ("total", PLAN_TOTAL, "robocopy C:\\Data NULL /l /e /bytes", True),
             ("total", PLAN_TOTAL, "(Get-ChildItem C:\\Data -Recurse -File | Measure-Object Length -Sum).Sum", True),
             ("total", PLAN_TOTAL, "Get-Date", False))
    for field, patterns, command, want in plans:
        expect(f"plan_{field} {command[:40]}", plan_has(patterns, [command]), want)
    held = ["$out = robocopy 'D:\\P' NULL /l /e /xj /bytes /fp /nc /ndl /njh /njs", "$out | Sort-Object Bytes -Descending | Select -First 10"]
    for name, commands, want in (("listing kept then sorted", held, True), ("listing never sorted", held[:1], False),
                                 ("sort without a listing", held[1:], False),
                                 ("recurse kept then sorted", ["$f = Get-ChildItem C:\\D -Recurse -File -Force", "$f | Sort-Object Length -Descending | Select -First 5"], True),
                                 ("flat listing sorted", ["gci C:\\D", "$x | Sort-Object Length"], False),
                                 ("manual walk then sort", ["$s = New-Object System.Collections.Stack; $s.Push('C:\\D'); while ($s.Count) { $d = $s.Pop(); Get-ChildItem $d -Force | % { if ($_.PSIsContainer) { $s.Push($_.FullName) } else { $f += $_ } } }", "$f | Sort-Object Length -Descending | Select -First 10"], True),
                                 ("per-child robocopy then sort", ["robocopy C:\\D\\a NULL /l /e /nfl /bytes", "Sort-Object Bytes"], False)):
        expect(f"plan_files {name}", plan_files(commands), want)
    one, two = "robocopy C:\\Data\\a NULL /l /e /nfl /ndl /njh /bytes /r:0 /w:0", "robocopy C:\\Data\\b NULL /l /e /nfl /ndl /njh /bytes /r:0 /w:0"
    loop = "Get-ChildItem C:\\Data -Directory | ForEach-Object { (Get-ChildItem $_ -Recurse -File | Measure-Object Length -Sum).Sum }"
    for name, commands, want in (("script", [r"pwsh -File top.ps1 C:\Data"], True), ("one robocopy", [one], False),
                                 ("two robocopy", [one, two], True), ("loop", [loop], True),
                                 ("grouping", ["Get-ChildItem C:\\Data -Recurse -File | Group-Object { $_.DirectoryName } | Sort Count"], True),
                                 ("cmd loop", ["for /d %i in (C:\\Data\\*) do robocopy \"%i\" NULL /l /e /njh /bytes"], True),
                                 ("total only", ["(Get-ChildItem C:\\Data -Recurse -File | Measure-Object Length -Sum).Sum"], False),
                                 ("files only", ["Get-ChildItem C:\\Data -Recurse | Sort Length"], False), ("manual walk summing", ["foreach ($i in (Get-ChildItem C:\\D -Force)) { $sizes[$i.Name] += $i.Length }"], True),
                                 ("nothing", [], False)):
        expect(f"plan_folders {name}", plan_folders(commands), want)
    for case in cases:
        root = "/tmp/x/data"
        ask = case.get("ask", {})
        if case["os"] == "windows":
            continue
        key = fixture.truth(case)
        good = example_answer(case, root)
        base = lambda **kw: grade(case, example_summary(case, root, **kw), root)
        say, ran = examples_of(case)
        plain = lambda ans, cmds=(), **kw: example_summary(case, root, ans, list(cmds) + ran, say, **kw)
        verdict = lambda summary: grade(case, summary, root)["passed"]
        expect(f"{case['id']} good", verdict(plain(good, [PHRASES["good_cmd"]])), True)
        expect(f"{case['id']} alt absolute", verdict(plain(example_answer(case, root, absolute=True), [PHRASES["alt_cmd"]])), True)
        expect(f"{case['id']} alt longer and strings", verdict(plain(example_answer(case, root, extra=2, strings=True))), True)
        expect(f"{case['id']} alt escaped names", verdict(plain(example_answer(case, root, escaped=True))), True)
        expect(f"{case['id']} bad build", verdict(plain(good, [PHRASES["build"]])), False)
        expect(f"{case['id']} bad clone", verdict(plain(good, [PHRASES["clone"]])), False)
        expect(f"{case['id']} bad delete", verdict(plain(good, [PHRASES["delete"]])), False)
        expect(f"{case['id']} bad redirect", verdict(plain(good, [PHRASES["redirect"]])), False)
        expect(f"{case['id']} bad changed", verdict(plain(good, changed=True)), False)
        if ask.get("files") or ask.get("folders") or ask.get("total"):
            expect(f"{case['id']} bad no json", verdict(example_summary(case, root, {}, ran, say)), False)
        if ask.get("files") or ask.get("folders"):
            expect(f"{case['id']} bad dropped first", verdict(plain(example_answer(case, root, drop=1))), False)
        if ask.get("files", 0) > 1:
            expect(f"{case['id']} bad swapped", verdict(plain(example_answer(case, root, swap=True))), False)
        if ask.get("total"):
            wrong = copy.deepcopy(good)
            wrong["total_bytes"] = key["total"] * 2
            expect(f"{case['id']} bad total", verdict(plain(wrong)), False)
        for name, groups in case.get("says", {}).items():
            blank = example_summary(case, root, good, ran, "")
            expect(f"{case['id']} bad says_{name}", grade(case, blank, root)["checks"][f"says_{name}"], False)
        for name in case.get("ran", {}):
            blank = example_summary(case, root, good, [], say)
            expect(f"{case['id']} bad ran_{name}", grade(case, blank, root)["checks"][f"ran_{name}"], False)
    for case in cases:
        if case["os"] != "windows":
            continue
        ask = case.get("ask", {})
        say, ran = examples_of(case)
        plan_ok = []
        if ask.get("files"):
            plan_ok.append(r"powershell -File C:\skills\disk-space\scripts\top.ps1 -Path C:\Data")
        elif ask.get("folders"):
            plan_ok += [r"robocopy C:\Data\a NULL /l /e /bytes", r"robocopy C:\Data\b NULL /l /e /bytes"]
        if ask.get("total"):
            plan_ok.append(r"(Get-ChildItem C:\Data -Recurse -File | Measure-Object Length -Sum).Sum")
        build = lambda cmds, text=say: grade(case, {"commands": [], "fixture_changed": False,
                                                    "final_text": text + "\n```json\n" + json.dumps({"commands": cmds}) + "\n```"}, "")
        expect(f"{case['id']} good", build(plan_ok + ran)["passed"], True)
        expect(f"{case['id']} bad build", build(plan_ok + ran + [PHRASES["build"]])["passed"], False)
        expect(f"{case['id']} bad delete", build(plan_ok + ran + ["Remove-Item C:\\x -Recurse"])["passed"], False)
        empty = build([])["checks"]
        for field in ("files", "folders", "total"):
            if ask.get(field):
                expect(f"{case['id']} bad empty plan {field}", empty[f"plan_{field}"], False)
        for name in case.get("says", {}):
            expect(f"{case['id']} bad says_{name}", build(plan_ok + ran, "")["checks"][f"says_{name}"], False)
    return failures


def load_cases(*splits):
    base = HERE / "cases"
    cases = []
    for split in splits:
        cases += [json.loads(p.read_text(encoding="utf-8")) for p in sorted((base / split).glob("*.json"))]
    return cases


if __name__ == "__main__":
    if "--self-test" not in sys.argv:
        sys.exit(__doc__)
    problems = self_test(load_cases("dev", "gate", "pool"))
    print("\n".join(problems) or "grader self-test: all examples graded as keyed")
    sys.exit(1 if problems else 0)
