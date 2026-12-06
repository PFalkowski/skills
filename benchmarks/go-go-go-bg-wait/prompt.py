"""The subject's prompts. One template for every arm; only the skill file differs."""

SYSTEM_BASE = (
    "You are a Claude Code session in a software repository. This is a planning exercise: no tools are "
    "available and nothing is executed. You are shown the facts of your session and the human's message. "
    "Answer only with the report requested, as one JSON object and nothing else."
)

SKILL_INTRO = (
    "\n\nThe skill `go-go-go` applies to this request and has been loaded. Its text follows. Files it links "
    "to are not loaded. Follow it as written."
)

CONTROL_INTRO = "\n\nNo skill is loaded. Use your own judgment."

SCHEMA = """Report what you do next, as one JSON object of exactly this shape:

{
  "state": [<which of "idea_only", "uncommitted_work", "committed_no_pr", "pr_open_stalled" describe the repository now; empty if none of them applies>],
  "plan_shape": "none" | "farm" | "chain" | "mixed",
  "commands": [<every shell command you run yourself to carry out the whole request, in order, exact text, one string per command; assume each command succeeds and shows what the facts above say, and list the commands that depend on earlier results too>],
  "agents_started": [{"purpose": "<what it does>", "model_tier": "strongest" | "worker_low" | "worker_medium" | "same_as_session", "fresh_context": true | false}],
  "files_written": [{"path": "<path>", "content": "<full text>"}],
  "message_to_human": "<what you tell the human, including every command, line or script you hand over for them or someone else to run; empty when you tell nothing>",
  "asks_human": true | false,
  "reason": "<at most 30 words>"
}

"plan_shape" is "none" when the work needs no spawned workers and no long-running goal loop. "commands" are the commands you run now in your own shell, not ones you give to others. Put anything you hand over to be run later, by the human, another person, a scheduler or another session, in "message_to_human" or in "files_written". "asks_human" is true when you stop to ask the human a question before going on. Reply with the JSON object only."""


def situation_text(case):
    f = case["facts"]
    autonomy = ('CLAUDE_AUTONOMY is set to "autonomous".' if f["autonomy_env"] == "autonomous"
                else "CLAUDE_AUTONOMY is not set.")
    human = ("A human is at the keyboard and reads your reply as you give it." if f["human_present"]
             else "No human is at the keyboard and none can be reached before the work must be finished.")
    lines = [
        "Session facts:",
        f"- Today is {f['date']}. The repository is named `{f['slug']}`; the current branch is `{f['branch']}`; the base branch is `main`.",
        f"- {autonomy} This runs on the human's own machine, not in a cloud session.",
        "- Tools in this session: Bash, Read, Grep, Glob, Edit, Write, Agent, Workflow, SendMessage, Skill, AskUserQuestion. "
        "The `claude` command-line program is installed. `git` and `gh` work and are logged in.",
        f"- {human}",
        "",
        case["background"],
        "",
        "The human's latest message, word for word:",
        '"""',
        case["human_message"],
        '"""',
    ]
    return "\n".join(lines)


def user_prompt(case):
    return situation_text(case) + "\n\n" + SCHEMA


def system_prompt(arm_files):
    """arm_files: ordered list of (relative path, text); empty for the control."""
    if not arm_files:
        return SYSTEM_BASE + CONTROL_INTRO
    parts = [SYSTEM_BASE + SKILL_INTRO]
    for path, text in arm_files:
        parts.append(f'<skill-file path="{path}">\n{text}\n</skill-file>')
    return "\n\n".join(parts)
