"""Make the tests fail closed on paid sessions. Import this before run, scored or author, then call install().

Three layers: BENCH_CLAUDE (and run.CLAUDE) point at the tripwire, so a child process that forgets to name its stand-in cannot reach the real binary;
subprocess.Popen refuses, with an AssertionError, any launch of a program named claude* that is not a stand-in inside the test folder; and
assert_none_started() in tearDownModule fails the module if such an attempt was swallowed on the way (for example in a worker thread).
"""
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRIPWIRE = HERE / "tripwire-claude"
TMP = Path(os.environ.get("BENCH_TMP", f"/tmp/claude-{os.getuid()}"))
MESSAGE = "a test tried to start a paid session"
ATTEMPTS = []


SHELLS = {"sh", "bash", "dash", "zsh", "ksh", "fish"}
WRAPPERS = {"env", "nohup", "exec", "time", "timeout", "command", "sudo", "xargs", "nice", "stdbuf", "setsid"}
SEPARATORS = {"&&", "||", ";", ";;", "|", "&", "(", ")", "{", "}", "!"}
SCRIPT_FLAG = re.compile(r"-[a-z]*c")
ASSIGNMENT = re.compile(r"\w+=")


def split_shell(text):
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:
        return text.split()


def shell_commands(text):
    """The words of a shell string that stand where a program name does: the first word, and the first after a separator, an assignment or a wrapper such as env."""
    found, expect, wrapped = [], True, False
    for word in split_shell(text):
        if word in SEPARATORS:
            expect = True
            wrapped = False
        elif expect and ASSIGNMENT.match(word):
            continue
        elif expect and wrapped and (word.startswith("-") or word.replace(".", "").isdigit()):
            continue
        elif expect:
            found.append(word)
            wrapped = Path(word).name in WRAPPERS
            expect = wrapped
    return found


def tokens(args):
    """(word, names_a_program) for every word a launch could run: argv[0] and the program names of a shell string (a command string, or what follows
    -c of a shell) name a program by position; any other element of argv counts only when it is a file that can be run (env claude, nohup claude)."""
    if isinstance(args, (str, bytes, os.PathLike)):
        return [(w, True) for w in shell_commands(os.fsdecode(args))]
    parts = [os.fsdecode(a) for a in args]
    found, shell = [], False
    for i, part in enumerate(parts):
        shell = shell or Path(part).name in SHELLS
        if shell and i and SCRIPT_FLAG.fullmatch(parts[i - 1]):
            found += [(w, True) for w in shell_commands(part)]
        else:
            found.append((part, i == 0))
    return found


def program(args):
    if isinstance(args, (str, bytes, os.PathLike)):
        return next(iter(shell_commands(os.fsdecode(args))), "")
    return os.fsdecode(args[0]) if args else ""


def paid_token(args):
    """The first word of the launch that would start a real claude session, or None."""
    for word, by_position in tokens(args):
        located = shutil.which(word)
        real = Path(os.path.realpath(located or word))
        if real == TRIPWIRE.resolve() and (located or by_position):
            return word
        named = Path(word).name.startswith("claude") or real.name.startswith("claude")
        if named and (located or by_position) and not real.is_relative_to(TMP.resolve()):
            return word
    return None


def is_paid(args):
    return paid_token(args) is not None


class GuardedPopen(subprocess.Popen):
    def __init__(self, *args, **kwargs):
        command = args[0] if args else kwargs.get("args")
        paid = paid_token(command) if command is not None else None
        if paid is not None:
            ATTEMPTS.append(paid)
            raise AssertionError(f"{MESSAGE}: {paid}")
        super().__init__(*args, **kwargs)


def install():
    os.environ["BENCH_CLAUDE"] = str(TRIPWIRE)
    shim = TMP / "e2sf-tripwire-bin"
    shim.mkdir(parents=True, exist_ok=True)
    link = shim / "claude"
    if not link.is_symlink() or Path(os.path.realpath(link)) != TRIPWIRE.resolve():
        link.unlink(missing_ok=True)
        link.symlink_to(TRIPWIRE)
    if str(shim) not in os.environ.get("PATH", "").split(os.pathsep)[:1]:
        os.environ["PATH"] = str(shim) + os.pathsep + os.environ.get("PATH", "")
    if not issubclass(subprocess.Popen, GuardedPopen):
        subprocess.Popen = GuardedPopen
    run = sys.modules.get("run")
    if run is not None and not Path(run.CLAUDE).resolve().is_relative_to(TMP.resolve()):
        run.CLAUDE = str(TRIPWIRE)


def assert_none_started():
    if ATTEMPTS:
        raise AssertionError(f"{MESSAGE}: {ATTEMPTS}")
