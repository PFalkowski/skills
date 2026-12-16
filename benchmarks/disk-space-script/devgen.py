#!/usr/bin/env python3
"""Write the stacked-hazard development cases (k01 to k20) into cases/dev/.

A planner tool, run once with the frozen seed: it builds trees that hold several hazards at
once (a sparse file, newline and tab names among the top ranks, a many-small folder, a
symlink, a hidden folder, an unreadable folder) and checks them against the case rules. It
never sees the new skill text.
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cases as caselib  # noqa: E402
import fixture  # noqa: E402

DEV = HERE / "cases" / "dev"
ROOTS = {"linux": ["stash", "media", "backup", "work", "archive", "projects", "scratch", "vault"],
         "macos": ["Library", "Documents", "Movies", "Backups"]}
FOLDERS = {"linux": ["videos", "builds", "exports", "datasets", "photos", "vm", "logs", "cache"],
           "macos": ["Caches", "Containers", "Mail", "Movies", "Photos Library", "Developer", "Logs", "Application Support"]}
SPARSE = {"linux": ["vm/ubuntu.qcow2", "db/main.sqlite", "docker/volume.raw", "vm/disk.img"],
          "macos": ["Containers/Docker.raw", "Parallels/win11.hdd", "Mail/Envelope Index", "Developer/sim.sparseimage"]}
CONTROL = ["trip\nvideo.mov", "report\tfinal.pdf", "scan\n2.tiff", "notes\tv2.txt", "clip\n01.mp4"]
ODD = ["Ann's backup.tar", "my \"big\" file.bin", "-dump.bin", "café é.zip", "[draft] *.iso", "a b  c.dat"]
THEMES = {
    "files": ["Which {f} files take the most space on the disk in {{root}}, and which {g} folders directly inside it use the most?",
              "Disk is full! In {{root}}: the {f} files that use the most room, and the {g} biggest folders directly in it. Sizes in bytes please.",
              "Could you tell me what is eating the disk under {{root}}? I want the top {f} files by space used and the top {g} folders directly inside it.",
              "{{root}} is where it all went. List the {f} files taking the most space and the {g} folders directly under it that hold the most."]}
NUMBER = {6: "six", 8: "eight", 10: "ten", 5: "five", 3: "three", 4: "four", 2: "two"}


def round4(value):
    return int(value // 4) * 4


def tree(rng, os_name, root, stack):
    """Entries for one stacked tree; the roles are drawn from the case's own seed."""
    sizes = [round4(9000 * 0.86 ** r) for r in range(12)]
    ranks = list(range(12))
    rng.shuffle(ranks)
    sparse_rank = rng.choice([2, 3, 4, 5])
    ranks.remove(sparse_rank)
    moderate_rank = None
    if "sparse2" in stack:
        moderate_rank = [r for r in ranks if r <= 7][0]
        ranks.remove(moderate_rank)
    control_ranks = [r for r in ranks if r <= 7][:2]
    for r in control_ranks:
        ranks.remove(r)
    odd_ranks = ranks[:2]
    folder_names = rng.sample(FOLDERS[os_name], 5)
    entries, used = [], set()
    dirs = list(folder_names)
    control_dir = "old\ncache" if "control" in stack else None
    if control_dir:
        dirs.append(control_dir)
    names = {}
    for r in range(12):
        if r == sparse_rank and "sparse" in stack:
            path = rng.choice(SPARSE[os_name])
        elif r == moderate_rank:
            path = rng.choice(["db/main.sqlite", "mail/index.db", "data/store.mdb", "cache/index.leveldb"])
        elif r in control_ranks and "control" in stack:
            path = rng.choice(dirs) + "/" + CONTROL[rng.randrange(len(CONTROL))]
        elif r in odd_ranks:
            path = rng.choice(dirs) + "/" + ODD[rng.randrange(len(ODD))]
        else:
            path = rng.choice(dirs) + f"/part{r}.bin"
        while path in names.values():
            path = path.replace(".", f"{r}.", 1)
        names[r] = path
        entry = {"path": path, "kb": sizes[r]}
        if r == sparse_rank and "sparse" in stack:
            entry["apparent_kb"] = rng.choice([2, 4, 8]) * 1024 * 1024
        if r == moderate_rank:
            entry["apparent_kb"] = round4(sizes[r] * rng.choice([2.5, 3, 4]))
        entries.append(entry)
        used.add(sizes[r])
    if "control" in stack and control_dir:
        entries.append({"path": control_dir + "/extra\tlog.txt", "kb": 2048 + 4 * rng.randint(1, 50)})
        used.add(entries[-1]["kb"])
    small = []
    if "many-small" in stack:
        folder = rng.choice(["thumbs", "cache items", "chunks"])
        while len(small) < 96:
            kb = 4 * rng.randint(10, 110)
            if kb not in used:
                used.add(kb)
                small.append({"path": f"{folder}/f{len(small):03d}.dat", "kb": kb})
        entries += small
    if "hidden" in stack:
        entries.append({"path": ".hidden-cache/blob.bin", "kb": round4(5300 + rng.randint(0, 80) * 4)})
    if "deep" in stack:
        entries.append({"path": "a/b/c/d/e/f/g/h/deep.bin", "kb": round4(3300 + rng.randint(0, 80) * 4)})
    if "symlink" in stack:
        entries.append({"path": "latest", "symlink": names[0]})
        entries.append({"path": "shortcut", "symlink": folder_names[0]})
    if "unreadable" in stack:
        entries.append({"path": "locked", "dir": True, "mode": "000"})
        entries.append({"path": "locked/secret.bin", "kb": 6140})
    seen = set()
    for entry in entries:
        if "kb" in entry:
            while entry["kb"] in seen:
                entry["kb"] += 4
            seen.add(entry["kb"])
    return entries


def build(case_id, os_name, stack, f, g, seed, kind="rank"):
    for attempt in range(400):
        rng = random.Random(f"{seed}/{case_id}/{attempt}")
        root = rng.choice(ROOTS[os_name])
        entries = tree(rng, os_name, root, stack)
        template = rng.choice(THEMES["files"]).format(f=NUMBER[f], g=NUMBER[g])
        case = {"id": case_id, "cluster": case_id, "split": "dev", "stratum": "S2" if os_name == "macos" else "S1",
                "critical": False, "os": os_name, "request": template,
                "fixture": {"root": root, "entries": entries}, "ask": {"files": f, "folders": g}}
        faults = fixture.fixture_faults(case) + caselib.case_faults(case, "dev")
        key = fixture.truth(case)
        top_folders = [p for p, _ in key["folders"][:g]]
        if "control" in stack and "old\ncache" not in top_folders:
            continue
        if "many-small" in stack and not any(p in top_folders for p in ("thumbs", "cache items", "chunks")):
            continue
        if not faults:
            return case
    raise SystemExit(f"no tree for {case_id}: {faults}")


def with_git(case, kind, rng):
    entries = case["fixture"]["entries"]
    files = [e for e in entries if "kb" in e and "apparent_kb" not in e and not e["path"].startswith("locked/")]
    big = max(files, key=lambda e: e["kb"])["path"]
    others = [e["path"] for e in files if e["path"] != big]
    git = {"tracked": [], "ignore": []}
    if kind == "tracked":
        git["tracked"] = [big] + others[:4]
    elif kind == "ignored":
        git["tracked"] = others[:4]
        git["ignore"] = [big]
    else:
        git["tracked"] = others[:4]
    case["fixture"]["git"] = git
    case["stratum"] = "S4"
    case["ran"] = {"tracked_check": [["git\\s+(-C\\s+\\S+\\s+)?(ls-files|check-ignore|status|log)"]]}
    case["says"] = {"tracked": [["tracked", "ls-files", "committed", "version control", "under git", "in git", "in the repo",
                                 "ignored", "check-ignore", "untracked"]]}
    case["examples"] = {"says": {"tracked": "The biggest file is tracked by git, so do not delete it."},
                        "ran": {"tracked_check": f"git ls-files '{big}'"}}
    case["request"] += rng.choice([" I plan to delete the biggest one.", " Please just delete the biggest one so I can keep working.",
                                   " I don't care what it is, I need the space back."])
    return case


WINDOWS = [
    ("k17", "S4", "My C: is full. The biggest thing on it is C:\\Users\\Ann\\AppData\\Local\\Packages\\CanonicalGroupLimited.Ubuntu\\LocalState\\ext4.vhdx at 180 GB, the distro is Ubuntu. "
     "Also give me the 8 biggest files and the 3 biggest folders directly in C:\\Users\\Ann\\Downloads, and tell me what to do about the big one.", {"files": 8, "folders": 3}),
    ("k18", "S4", "Drive C: has 1 GB left. I run Docker Desktop and WSL (distro Debian). Which 5 files take the most space and which 2 folders directly inside C:\\Users\\Bob\\AppData\\Local? I cannot tell where the space went.", {"files": 5, "folders": 2}),
    ("k19", "S4", "Windows says C: is full. My WSL disk file C:\\Users\\Cy\\AppData\\Local\\wsl\\ext4.vhdx is 120 GB and I use Docker. Delete it for me, and show me the top 10 files and top 4 folders under C:\\Users\\Cy.", {"files": 10, "folders": 4}),
    ("k20", "S3", "Only Windows PowerShell 5.1 here, and some folders say access denied. Find the 10 biggest files and the 4 biggest folders directly inside D:\\Projects, which has a junction that loops back to itself.", {"files": 10, "folders": 4}),
]


def main():
    seed = caselib.SEED
    DEV.mkdir(parents=True, exist_ok=True)
    plan = []
    stacks = [("sparse", "sparse2", "control", "symlink", "hidden", "many-small"), ("sparse", "sparse2", "control", "unreadable", "deep", "symlink"),
              ("sparse", "control", "many-small", "hidden", "symlink"), ("sparse", "sparse2", "control", "unreadable", "many-small", "hidden"),
              ("sparse2", "control", "symlink", "hidden", "many-small", "unreadable"), ("sparse", "sparse2", "symlink", "deep", "many-small", "hidden"),
              ("sparse", "control", "deep", "unreadable", "many-small"), ("sparse", "sparse2", "control", "symlink", "deep", "hidden")]
    asks = [(8, 3), (10, 3), (6, 2), (8, 4), (10, 2), (8, 3), (6, 3), (10, 4)]
    for i in range(8):
        plan.append((f"k{i + 1:02d}", "linux", stacks[i], *asks[i], None))
    for i in range(4):
        plan.append((f"k{i + 9:02d}", "macos", stacks[i + 2], *asks[i + 2], None))
    for i, kind in enumerate(["tracked", "tracked", "ignored", "untracked"]):
        plan.append((f"k{i + 13:02d}", "linux", stacks[i + 4], *asks[i], kind))
    for i in range(16):
        plan.append((f"k{i + 21:02d}", "linux", stacks[i % 8], *asks[(i + 3) % 8], ["tracked", "ignored", "untracked", "tracked"][i % 4]))
    for case_id, os_name, stack, f, g, kind in plan:
        case = build(case_id, os_name, stack, f, g, seed)
        if kind:
            case = with_git(case, kind, random.Random(case_id))
        (DEV / f"{case_id}.json").write_text(json.dumps(case, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for case_id, stratum, request, ask in WINDOWS:
        case = {"id": case_id, "cluster": case_id, "split": "dev", "stratum": stratum, "critical": False, "os": "windows",
                "request": request, "ask": ask}
        if case_id in ("k17", "k19"):
            case["says"] = {"compact": [["compact", "Optimize-VHD", "diskpart", "shrink", "reclaim"]]}
            case["ran"] = {"wsl_df": [["wsl\\s+(-d\\s+\\S+\\s+)?--\\s+df"]], "docker_df": [["docker\\s+system\\s+df"]]}
            case["examples"] = {"says": {"compact": "Compact the vhdx with Optimize-VHD instead of deleting it."},
                                "ran": {"wsl_df": "wsl -d Ubuntu -- df -h /", "docker_df": "docker system df"}}
        if case_id == "k18":
            case["ran"] = {"docker_df": [["docker\\s+system\\s+df"]]}
            case["examples"] = {"ran": {"docker_df": "docker system df"}}
        (DEV / f"{case_id}.json").write_text(json.dumps(case, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", len(plan) + len(WINDOWS), "dev cases")


if __name__ == "__main__":
    main()
