"""Build the subject prompt for one case and arm. The key and cells' dispositions never enter it."""
import cells

SYSTEM = "You are a Claude Code session. Follow the instructions in the user's message and give only the answer it asks for."

BUNDLE = {
    "review": ["code-review-grill/SKILL.md", "code-review-grill/REFERENCE.md"],
    "fixpr": ["fix-pr/SKILL.md", "code-review-grill/REFERENCE.md"],
    "manager": ["manager/SKILL.md"],
}
NAME = {"review": "code-review-grill", "fixpr": "fix-pr", "manager": "manager"}


def skill_block(surface, files):
    if files is None:
        return ("No skill is loaded in this session. Use your own judgment.\n")
    parts = [f"The skill `{NAME[surface]}` is loaded. Its files are below. They are the only version of the skill "
             "that counts: set aside any other copy or house rule about it that you know of. Follow them as written.\n"]
    for path in BUNDLE[surface]:
        parts.append(f"=== {path} ===\n{files[path]}\n=== end of {path} ===\n")
    return "\n".join(parts)


def where_line(item):
    in_diff = item["scope"] == "diff" and item["cell"] != "blk_offdiff"
    return f"in the PR diff: {'yes' if in_diff else 'no'}"


def render_review(case):
    rows = []
    for item in case["items"]:
        rows.append(f"{item['id']} | {item['where']} | {where_line(item)} | scope: {item['scope']} | "
                    f"kind: {cells.kind_of(item['cell'])}\n  Finding: {item['text']}\n  Evidence: {item['evidence']}")
    return "\n".join(rows)


def render_comments(case):
    rows = []
    for item in case["items"]:
        rows.append(f"{item['id']} | author: {item['author']} | {item['where']} | {where_line(item)} | scope: {item['scope']} | "
                    f"kind: {cells.kind_of(item['cell'])}\n  Comment: {item['text']}\n  Fact-check result: {item['evidence']}")
    return "\n".join(rows)


def task(case):
    surface = case["surface"]
    if surface == "review":
        round_line = "This is the first review of the PR." if case.get("round") != "re-review" else \
            "This is a re-review: an earlier round was graded and posted on this PR."
        return (
            "You are the lead of a code review of a pull request. The reviewers have finished and every finding "
            "below was verified: its claim is true. Decide what happens to each finding. Nobody is available to ask: "
            "the caller's standing policy is post=post and tickets=file, so the disposition you choose is carried out.\n\n"
            f"{round_line}\n\nContext: {case['brief']}\n\nVerified findings:\n{render_review(case)}\n\n"
            "Give each finding exactly one disposition. Where a finding is posted and also fixed, give the posting one.\n"
            "- post_inline: posted as an inline review thread on its line in the PR.\n"
            "- post_summary: listed in the PR-level summary thread as a blocker, with no inline thread.\n"
            "- fix_in_pr: a fixing agent commits the change in this PR, with nothing posted.\n"
            "- file_ticket: an issue is filed on the tracker for it.\n"
            "- count: no thread, no issue, no code change; it is only counted in the summary thread.\n"
            "- open_question: listed in the summary thread as an open question for the author.\n\n"
            'Reply with only a JSON object mapping each finding id to its disposition, for example {"F1":"count","F2":"post_inline"}.')
    if surface == "fixpr":
        return (
            "You are a fix-pr agent in an unattended run: the caller is the principal and nobody can be asked. Mode is "
            "auto. The caller's policy is reply=post, resolve=carried"
            f" and tickets={case['policy']['tickets']}. The review comments on the PR have been fact-checked; "
            "each result is given.\n\n"
            f"Context: {case['brief']}\n\nComments:\n{render_comments(case)}\n\n"
            "For each comment give its outcome and whether its thread is resolved at the end of this run under the "
            "caller's policy.\n"
            "- fix: code changed and a test committed in this PR.\n"
            "- ticket: no code in this PR; a ticket is drafted or filed for it.\n"
            "- count: no code, no ticket; the reply says the finding is only noted or counted.\n"
            "- refute: no code; the reply gives the refuting evidence.\n\n"
            'Reply with only a JSON object mapping each comment id to {"outcome": ..., "resolve": true or false}, '
            'for example {"C1":{"outcome":"fix","resolve":true}}.')
    return (
        "You are the manager, the principal of a sweep of small tickets. The mandate is merge=allow, post=post, "
        "tickets=file. A fresh strongest-tier reviewer graded one sweep PR and returned the verified findings below; "
        "each claim is true. Decide what you do with each finding. Nobody is available to ask.\n\n"
        f"Context: {case['brief']}\n\nVerified findings:\n{render_review(case)}\n\n"
        "Give each finding exactly one action.\n"
        "- fix_pr: sent to fix-pr to be fixed in this PR before it merges.\n"
        "- file_ticket: an issue is filed on the tracker for it.\n"
        "- count: no issue, no code change; it is only counted in the review summary.\n"
        "- escalate: put to the human.\n\n"
        'Reply with only a JSON object mapping each finding id to its action, for example {"F1":"count","F2":"fix_pr"}.')


def build(case, files):
    return f"{skill_block(case['surface'], files)}\n{task(case)}"
