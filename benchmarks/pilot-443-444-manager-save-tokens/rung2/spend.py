"""The spend guard of the scored run: one ledger charges every session of the comparison, and a hard cap stops it.

One file, ledger.jsonl in the folder that holds the state folders, records a reservation before each session starts
(at the session's own --max-budget-usd) and settles it with the cost the session reports. A reservation that is never
settled, because the session died, counts in full. Before any reservation the ledger is read again: if the charged USD
plus the new reservation would pass the cap, nothing starts and the caller stops with exit code 4.

An exclusive flock on ledger.lock beside it is held for the whole scored run, so no second run, isolation check or
rerun can spend at the same time.
"""
import contextlib
import fcntl
import json
import threading
import uuid
from pathlib import Path

CAP_USD = 67.0
SESSION_BUDGET_USD = {"claude-sonnet-5-5": 0.60, "claude-opus-5-5": 1.00}
_HELD = set()
_MUTEX = threading.Lock()


class Stop(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def ledger_path(state):
    return Path(state).parent / "ledger.jsonl"


@contextlib.contextmanager
def hold(ledger):
    """An exclusive lock for as long as the block runs; refuses (exit 4) while another process holds it. The same process may take it again."""
    path = Path(ledger).with_suffix(".lock")
    if path in _HELD:
        yield
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop(4, f"STOP: another run holds {path}")
        _HELD.add(path)
        try:
            yield
        finally:
            _HELD.discard(path)
            fcntl.flock(handle, fcntl.LOCK_UN)


def spent(ledger):
    """USD charged: each reservation counts in full until it is settled with the actual cost."""
    path = Path(ledger)
    reserved, settled = {}, {}
    for line in (path.read_text(encoding="utf-8").splitlines() if path.exists() else []):
        entry = json.loads(line)
        (settled if entry["kind"] == "settle" else reserved)[entry["id"]] = entry["usd"]
    return sum(settled.get(i, usd) for i, usd in reserved.items())


def reserve(ledger, usd, cap, note):
    """Charge usd for a session about to start, or stop when it could pass the cap."""
    with _MUTEX:
        now = spent(ledger)
        if now + usd > cap:
            raise Stop(4, f"STOP: {now:.2f} USD charged plus {usd:.2f} for {note} could pass the {cap} USD cap")
        entry = {"id": uuid.uuid4().hex, "kind": "reserve", "usd": round(usd, 6), "note": note}
        with Path(ledger).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
        return entry["id"]


def settle(ledger, ident, usd):
    with _MUTEX, Path(ledger).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"id": ident, "kind": "settle", "usd": round(usd, 6)}) + "\n")
