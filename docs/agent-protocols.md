# Local agent handoff

Use the [research handoff schema](../workflows/handoff.schema.json) for topic phase transitions.
Use the [task and receipt templates](../workflows/task-receipts.json) for implementation assignments.
Exchange receipts as files or text under the agreed workspace. Keep absolute interpreter paths in local
execution evidence. Redact machine account names and temporary paths in any public copy. Keep
topic evidence paths relative to the topic and keep raw provider responses, private excerpts and keys local.

## Role instructions

- **Architecture** works read-only. Identify existing code, trust boundaries, permitted paths, failure
  behavior and executable acceptance checks. Record blockers and propose the smallest sufficient change.
- **Implementation** changes only paths authorized by the handoff. Preserve existing work, run the
  named checks and submit a status and evidence receipt including failures and skips.
- **Reviewer** inspects the actual diff, independently runs the checks, and records exact commands,
  output and exit codes. An unverified recommendation stays pending. A structural pass requires
  separate human review of sources and scientific findings.

## Optional workspace instructions

Paste the matching line into a project-scoped task prompt. The examples require no client installation or settings changes.

| Client | Workspace prompt |
| --- | --- |
| Codex | Apply this repository's AGENTS.md and the named role above. Use the task receipt and verify the working tree. |
| Antigravity | Open only the authorized workspace. Apply AGENTS.md and the selected role. Attach terminal evidence to the receipt. |
| Claude Code | Read AGENTS.md and this protocol from the current workspace. Use the task receipt and report command exits. |
| Cursor | In this workspace, reference AGENTS.md and this protocol. Apply the selected role and attach terminal evidence. |

This is a **Manual Protocol**. **Verified Native Automation** remains pending for all four clients.
The [synthetic exercise](../examples/review_demo.py) runs the CLI and checks generated files independently
of any client. The exercise receipt covers an automated artifact check. Independent release review is separate.
