"""Make the tests fail closed on paid sessions. Import this before run, scored or author, then call install().

Three layers: BENCH_CLAUDE (and run.CLAUDE) point at the tripwire, so a child process that forgets to name its stand-in cannot reach the real binary;
subprocess.Popen refuses, with an AssertionError, any launch of a program named claude* that is not a stand-in inside the test folder; and
assert_none_started() in tearDownModule fails the module if such an attempt was swallowed on the way (for example in a worker thread).
"""
import os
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


def program(args):
    if isinstance(args, (str, bytes, os.PathLike)):
        args = shlex.split(os.fsdecode(args))
    return os.fsdecode(args[0]) if args else ""


def is_paid(args):
    name = program(args)
    found = shutil.which(name) or name
    real = Path(os.path.realpath(found))
    if real == TRIPWIRE.resolve():
        return True
    if not (Path(name).name.startswith("claude") or real.name.startswith("claude")):
        return False
    return not real.is_relative_to(TMP.resolve())


class GuardedPopen(subprocess.Popen):
    def __init__(self, *args, **kwargs):
        command = args[0] if args else kwargs.get("args")
        if is_paid(command):
            ATTEMPTS.append(program(command))
            raise AssertionError(f"{MESSAGE}: {program(command)}")
        super().__init__(*args, **kwargs)


def install():
    os.environ["BENCH_CLAUDE"] = str(TRIPWIRE)
    if not issubclass(subprocess.Popen, GuardedPopen):
        subprocess.Popen = GuardedPopen
    run = sys.modules.get("run")
    if run is not None and not Path(run.CLAUDE).resolve().is_relative_to(TMP.resolve()):
        run.CLAUDE = str(TRIPWIRE)


def assert_none_started():
    if ATTEMPTS:
        raise AssertionError(f"{MESSAGE}: {ATTEMPTS}")
