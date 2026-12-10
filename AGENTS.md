# GesturePC Development Instructions

## Start with the task

Read [PROGRESS.md](PROGRESS.md) for the current state and [TASKS.md](TASKS.md) for the next authorized task with satisfied dependencies. Consult the relevant requirement in [PRD.md](PRD.md), its boundary in [ARCHITECTURE.md](ARCHITECTURE.md), and the checks in [TESTING.md](TESTING.md). Read [DESIGN.md](DESIGN.md) when changing a user-facing flow. The source decisions and open items are identified in [PROGRESS.md](PROGRESS.md).

Confirmed owner decisions govern the rebuild. Proposed mechanics may be tried when authorized and reversible. Record what the experiment is testing. A material conflict or missing product requirement needs an owner decision before the affected work can proceed. Never infer approval from a backlog entry alone.

## Development loop

1. Check the branch, working tree, task dependencies, and acceptance criteria. Preserve existing user changes and establish the relevant test baseline.
2. Implement one small task through its normal entry point. Add or update the regression coverage needed for its behavior and failure paths.
3. Run focused tests. Review the diff against the requirement, safety boundaries, error handling, and scope. Remediate findings and rerun affected checks.
4. Run the full available regression suite and record commands and results. If a required hardware or acceptance check is pending, record the precise gap and leave the task open.
5. Update task status and [PROGRESS.md](PROGRESS.md) with evidence, open issues, and the next task. Review the final diff. When local commits are authorized, checkpoint the reviewed task in a focused commit. Otherwise leave the reviewed diff for the owner. Keep unrelated changes out of the checkpoint.

## Coding standards

- Keep recognition, binding resolution, and workflow rules deterministic and independent of Qt, cameras, and Win32. Inject clocks and adapters for tests. Use typed contracts at module boundaries.
- Prefer small readable changes, explicit error paths, and transaction boundaries that preserve consistent data. Reuse compatible logic within the rebuild and add dependencies only for a documented need.
- Keep camera work off the UI thread. Bound queues, handle cancellation at action boundaries, and verify that the safe test path has no execution capability.
- Keep product requirements, architectural constraints, verification procedures, and progress in their owning documents. Link across documents using requirement and task IDs.

## Permissions and stopping conditions

- Work within the authorized task and checkout. Ask before expanding scope, undertaking destructive work, changing dependency or deployment infrastructure outside the task, or writing to remote systems. Obtain authorization before pushing, opening or merging a PR, publishing, or deploying. Automatic production deployment is prohibited.
- Prohibit unauthorized resets, cleans, history rewrites, force pushes, and branch or file deletion. Keep secrets, credentials, local user data, and webcam footage out of Git, logs, and tool output.
- Use fake desktop adapters for routine testing. Real desktop actions, camera checks, and extension installation are owner-run or explicitly authorized.
- Stop the affected task after the same blocking failure persists through three distinct, evidence-driven remediation attempts, or immediately when an architectural conflict, missing requirement, unavailable dependency, or missing permission prevents a safe choice. Record the failure, attempts, relevant evidence, and the specific decision or permission needed. Continue independent authorized work where possible.
