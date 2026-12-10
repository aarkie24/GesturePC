# GesturePC Testing

## Automation strategy

GP-T01 establishes pytest and the supported Windows development environment. Use synthetic or consented recorded landmark fixtures, a fake camera, a fake monotonic clock, a fake foreground/context source, and fake Win32 action sinks. Use temporary SQLite databases and offscreen Qt for UI checks. Keep ordinary tests deterministic and free of real desktop input. Test failure and recovery through the same entry points used by the UI.

| Coverage area | Required regressions |
| --- | --- |
| Capture and registration | Two-hand observations, bounded buffering, shutdown and tracking loss. Wrong handedness is rejected. Check three valid bursts, all three pairwise comparisons, `0.95` inclusive, a sub-threshold comparison, and duplicate checks. |
| Recognition and timing | Unknown and ambiguous poses, a configurable `1 second` hold, release-to-rearm, second-hand arbitration, and remaining-single timing after an unbound pair. Include ordinary hand activity and similar poses in evaluation fixtures. |
| Persistence and context | Reopen persisted entities, reject duplicate names and ordered action sequences, deduplicate pair order, verify site → app → base resolution and no-match behavior. Add extension absence cases after GP-T19. |
| Execution and isolation | No desktop calls at startup or during safe tests even with a valid mapping, manual Run while Live is off, single-run admission, busy trigger discard, first error terminating the sequence, and emergency stop preventing remaining steps. |
| Cursor | Toggle, coordinate bounds, single left click and release rearm, frozen pointer on loss, safe reacquisition, stop exits mode, and free-hand workflow routing. |

## Verification commands

Run the following from the repository root in PowerShell after GP-T01 creates the development environment and suite:

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -m pytest -q -k '<task-specific-expression>'
.\.venv\Scripts\python.exe -m pytest -q
git diff --check
git status --short --branch
```

Replace the placeholder with the task's relevant tests. Use the configured Python interpreter if the development environment uses a different path. Record the exit status and pass, fail, and skip counts. A missing or uncollected suite does not satisfy the regression requirement. During documentation preparation, verify the intended files, Markdown links, cross-references, and diff scope.

## Owner checks on Windows 11

For GP-T02, the owner can run the 30-second probe from the repository root:

```powershell
.\.venv\Scripts\python.exe -m gesturepc --inspect-camera .models/hand_landmarker.task
```

For GP-T12, run the following one at a time. Focus a normal test window before the snap checks and have a media player session available for play/pause. During one run, press `Ctrl+Alt+Shift+X` within the five-second delay and verify that the action is cancelled before dispatch.

```powershell
.\.venv\Scripts\python.exe -m gesturepc.adapters.windows.verify minimize_all
.\.venv\Scripts\python.exe -m gesturepc.adapters.windows.verify snap_left
.\.venv\Scripts\python.exe -m gesturepc.adapters.windows.verify snap_right
.\.venv\Scripts\python.exe -m gesturepc.adapters.windows.verify media_play_pause
```

As later milestones land, use the full checklist:

1. Exercise left and right single-hand poses, a combined heart, a simultaneous independent pair, angled and crossed hands, and brief occlusion. Include ordinary movement and deliberate near-misses. Record runs, false triggers, misses, and any delays.
2. Run each built-in action through Workflow Management with Live off. Verify media play/pause from Live, the app-specific/base selection, and the emergency stop during a multi-step run. Confirm the safe view only reports detections.
3. Check cursor jitter at rest, movement lag, edge reach, click rearm, loss and automatic recovery, and a workflow gesture made with the free hand. Compare raw and filtered motion.
4. Once the Chrome milestone lands, switch between two differently bound sites, Chrome with no applicable site rule, and another foreground app. Verify the expected binding in each case.

Capture observations and conditions alongside measured latency and background CPU/RAM use. The owner supplies hardware evidence.

## Completion requirements

Run the focused tests and full available regression suite after the final remediation. Review the diff and match every acceptance criterion to evidence. Capture manual pass, fail, or pending status for applicable owner checks. A required failed, skipped, or unrun check keeps the affected task open. Record exact commands, outcomes, and follow-ups in [PROGRESS.md](PROGRESS.md), then follow the checkpoint procedure in [AGENTS.md](AGENTS.md).
