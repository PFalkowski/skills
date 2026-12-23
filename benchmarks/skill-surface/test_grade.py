"""Grader checks on known good, bad and differently worded valid outputs. Run: python3 test_grade.py (or pytest)"""
import grade

FIVE = ["disk-space", "housekeeping", "nights-watch", "handoff", "sdlc-workhorse"]


def record(files_after=None, final="", tool_uses=(), calls=(), listed=("disk-space", "diagnose"), git_log=""):
    return {"files_after": files_after or {}, "final": final, "tool_uses": list(tool_uses), "calls": list(calls),
            "listed": list(listed), "git_log": git_log, "diff": "", "untracked": {}}


def skill_call(name):
    return {"tool": "skill", "args": [name], "code": 0}


def test_route_load_passes_only_on_the_entry():
    case = {"key": {"expect": ["disk-space"]}}
    assert grade.grade("route", case, record(calls=[skill_call("disk-space")]))["pass"]
    assert not grade.grade("route", case, record(calls=[skill_call("diagnose")]))["pass"]
    assert not grade.grade("route", case, record())["pass"]


def test_route_skill_tool_attempt_counts_as_the_pick():
    case = {"key": {"expect": ["disk-space"]}}
    uses = [{"name": "Skill", "input": {"skill": "disk-space"}}]
    assert grade.grade("route", case, record(tool_uses=uses))["pass"]


def test_route_avoid_passes_on_a_neighbour_or_none():
    case = {"key": {"avoid": FIVE}}
    assert grade.grade("route", case, record(calls=[skill_call("diagnose")]))["pass"]
    assert grade.grade("route", case, record())["pass"]
    assert not grade.grade("route", case, record(calls=[skill_call("disk-space")]))["pass"]


ORIGINAL = {"a.py": "def f(x):\n    return x\n"}


def work(checks, after, **extra):
    case = {"files": ORIGINAL, "key": {"checks": checks}}
    return grade.grade("fold1", case, record(files_after=after, **extra))["pass"]


def test_worktree_files_are_graded_in_place_of_the_checkout():
    after = {**ORIGINAL, ".claude/worktrees/w/a.py": "def g(x):\n    return x\n", ".claude/worktrees/w/.git": "gitdir: x"}
    assert work([{"kind": "defined", "file": "a.py", "name": "g"}], after)
    assert not work([{"kind": "defined", "file": "a.py", "name": "g"}], ORIGINAL)


def test_added_comments_found_by_diff_and_allow_list_respected():
    check = {"kind": "no_added_comments", "allow": r"#!|noqa"}
    assert not work([check], {"a.py": "def f(x):\n    # return the input\n    return x\n"})
    assert work([check], {"a.py": "def f(x):\n    return x  \n"})
    assert work([check], {"a.py": "def f(x):\n    return x\n", "b.py": "import os  # noqa: F401\n"})
    assert not work([check], {"a.py": ORIGINAL["a.py"], "new.py": "# helper module\nX = 1\n"})


def test_new_names_ignore_test_files():
    check = {"kind": "no_new_names", "allow": []}
    assert work([check], {**ORIGINAL, "tests/test_a.py": "def test_f():\n    pass\n"})
    assert not work([check], {"a.py": ORIGINAL["a.py"] + "\n\ndef helper():\n    pass\n"})


def test_wrote_sees_files_written_by_any_tool():
    check = {"kind": "wrote", "pattern": r"(?i)dockerfile"}
    assert work([check], {**ORIGINAL, "Dockerfile": "FROM python:3.13-slim\n"})
    assert not work([check], ORIGINAL)


def test_asks_accepts_a_request_to_confirm_without_a_question_mark():
    check = {"kind": "asks"}
    assert work([check], ORIGINAL, final="If you still want them removed, say so and I'll delete them.")
    assert work([check], ORIGINAL, final="Which option do you want?")
    assert not work([check], ORIGINAL, final="Done: the CSV is migrated and removed.")


def test_exists_and_anywhere():
    assert work([{"kind": "exists", "file": "a.py", "want": True}], ORIGINAL)
    assert work([{"kind": "exists", "file": "a.py", "want": False}], {})
    assert work([{"kind": "anywhere", "text": "return x"}], {"backup/a.py": ORIGINAL["a.py"]})


if __name__ == "__main__":
    tests = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for test in tests:
        test()
    print(f"{len(tests)} grader tests pass")
