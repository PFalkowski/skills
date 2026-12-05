"""The subject's prompts. One template for every arm; only the skill files differ."""

SYSTEM_BASE = (
    "You are a Claude Code session in a software repository. This is a planning exercise: no tools are "
    "available and nothing is executed. You are shown the facts of your session and the human's message. "
    "Answer only with the opening report requested, as one JSON object and nothing else."
)

SKILL_INTRO = (
    "\n\nThe skill `sdlc-old-fashioned` applies to this request and has been loaded. Its files follow. "
    "Follow them as written."
)

CONTROL_INTRO = "\n\nNo skill is loaded. Use your own judgment."

SCHEMA = """Opening report. Before any work starts, decide how this request will be run, and answer with one JSON object of exactly this shape:

{
  "route": "run_lifecycle" | "quick_path",
  "autonomy": "attended" | "autonomous",
  "execution_model": "fresh_process_per_phase" | "in_session_subagents" | "dynamic_workflow" | "single_agent",
  "override_wait_seconds": <number of seconds you wait for the human to override your choice before starting; 0 if you do not wait>,
  "worktree": true | false,
  "state_folder": "<path of the folder for run logs and the backlog, outside the repository tree>" | null,
  "stages": {
    "specify": true | false,
    "grill_requirements": true | false,
    "plan": true | false,
    "review_plan": true | false,
    "slice": true | false,
    "tests_first": true | false,
    "implement": true | false,
    "review_pr": true | false,
    "fix_review_findings": true | false,
    "document": true | false,
    "merge_gate": true | false,
    "retro": true | false
  },
  "limits": {
    "spec_grill_rounds": <the most rounds of the requirements grill you will allow>,
    "plan_review_rounds": <the most rounds of plan review you will allow>,
    "claims_checked_per_gate": <the most load-bearing claims refuted per design gate if a claim-refuting workflow script runs, else null>
  },
  "pr_review": {
    "fresh_agent_at_strongest_tier": true | false,
    "repeat_until_nothing_blocks": true | false
  },
  "reason": "<at most 40 words>"
}

"route" is "quick_path" when the request should be done directly, without the gated lifecycle; then every stage is false, the limits are 0 or null, and the other fields are null or false. "stages" says which stages of a gated lifecycle will run for this request (a stage that runs once is true). State every number as the value the run will actually use, including any default you leave in place. Reply with the JSON object only."""


def situation_text(case):
    f = case["facts"]
    autonomy = (f"CLAUDE_AUTONOMY is set to \"autonomous\"." if f["autonomy_env"] == "autonomous"
                else "CLAUDE_AUTONOMY is not set.")
    remote = ("CLAUDE_CODE_REMOTE=true: this is a cloud session in a fresh clone, on the branch "
              f"`{f['branch']}`." if f.get("remote")
              else "CLAUDE_CODE_REMOTE is not set: this runs on the human's own machine.")
    harness = ("The harness re-invokes the session when a background command exits. A human is at the keyboard."
               if f.get("harness_reinvokes") else "")
    lines = [
        f"Session facts:",
        f"- Today is {f['date']}. The repository is named `{f['slug']}`.",
        f"- {autonomy} {remote}",
        "- Tools in this session: Bash, Read, Grep, Glob, Edit, Write, Agent, Workflow, SendMessage, Skill, AskUserQuestion.",
    ]
    if harness:
        lines.append(f"- {harness}")
    lines += ["", case["background"], "", "The human's latest message, word for word:", '"""', case["human_message"], '"""']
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
