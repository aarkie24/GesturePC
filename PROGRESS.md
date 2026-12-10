# GesturePC Progress

## Current baseline

The `rebuild` checkout tracks `origin/rebuild` and started from the empty tree at `ae28143`. The desktop launcher opens Live Monitor. The workflow engine and Windows controls are implemented independently of the desktop views.

The authoritative decisions are in [GesturePC-Project-Decisions.md](../GesturePC-Project-Decisions.md), a workspace file outside this repository. It is available in the current `D:\projects` workspace. For a standalone clone, the confirmed requirements are carried in [PRD.md](PRD.md) and the agreed technical direction in [ARCHITECTURE.md](ARCHITECTURE.md). The source snapshot inspected had SHA-256 `D99CC5C3ECE8F10C89E39684810F7AA8864550825F8B86B406A975CD3FAE1DD6`.

## Historical inspection

- `594e060`, before the rebuild branch's six legacy-file removals, held the earlier Python scripts and README. Those scripts imported OpenCV, MediaPipe, and PyAutoGUI. They represent the original gesture and desktop prototype.
- The separate `gesturePC updated` checkout at `f2aefa5` contains the later modular Python 3.11, PySide6, SQLite, MediaPipe, and OpenCV prototype. Its dependency manifests and tests are historical references. It implemented static and dynamic gesture recognition and test UI. The app wired `live_sink=None` and had placeholder Workflow Studio and Settings tabs. Its README's broader architecture describes work that its milestone plan schedules later.
- The prior inspection ran 89 passing tests in that legacy checkout, with no real-webcam verification. The legacy checkout had eight local edits and was inspected read-only here. Its tests and dependency pins do not establish a baseline for `rebuild`.

## Decisions and design tension

| Item | Established direction and remaining decision | Resolve by |
| --- | --- | --- |
| Registration versus runtime scores | Three burst averages must meet the approved `0.95` pairwise gate. Tune the live cutoff and duplicate cutoff separately. `0.90` for duplicates is an experimental starting point. Choose burst duration, frame quality and retake policy. | GP-T04–GP-T07 |
| Hand arbitration | Combined gestures and pairs are in scope, with a configurable `1 second` default hold. Decide ambiguous combined-vs-pair ties and the behavior for unstable handedness or partial tracking loss before Live uses the matcher. | GP-T08, GP-T14 |
| Manual Run versus safe recognition | Explicit manual Run can perform real actions with Live off, while safe gesture testing has zero action access. Keep the entry points separate. Decide how the UI handles switching into safe testing while a run is already active. | GP-T15–GP-T16 |
| Cursor resume and role assignment | The pinch toggles persistent mode and tracking loss freezes movement. Resume automatically after qualifying reacquisition. Confirm which hand controls the cursor, whether reacquisition requires the control pose, click hold timing, and smoothing settings. | GP-T17–GP-T18 |
| Emergency stop | The Win32 adapter defaults to Ctrl+Alt+Shift+X. Workflow execution stays unavailable if registration fails. Verify the physical shortcut during the owner desktop check and repeat against pointer actions when cursor mode lands. | GP-T12, GP-T17 |
| Chrome fallback | App-level bindings come first. Site → app → base precedence is decided for known context. Decide host/path granularity, stale or missing site treatment, and the bridge before enabling site-based execution. | GP-T19 |
| Runtime and performance | Stack and target hardware are decided. Select supported versions and a model in bootstrap. Measure latency, resource use, and recognition errors before asking for numeric release targets. Old benchmark targets and package pins are historical. | GP-T01–GP-T02, GP-T18 |

Earlier prototype defaults such as dynamic swipes and dragging, and examples such as opening YouTube or the college portal, were superseded by the narrower v1 scope in [PRD.md](PRD.md). The archived plans' execution claims and numeric targets apply to historical design work.

## Next step

GP-T16 is next. Continue with the dependency order in [TASKS.md](TASKS.md).

## Development evidence

- **GP-T01 complete.** Editable install in `.venv`, `pip check`, offscreen Qt startup, `gesturepc --check-tracker .models/hand_landmarker.task`, and `python -m pytest -q` passed on Windows build 26300. The suite passed 2 tests. Verified Python 3.11.9, MediaPipe 0.10.33, OpenCV 4.14.0, NumPy 2.4.6, and PySide6 Essentials 6.12.1. The CPU check processed a blank frame using the checksum-verified model. MediaPipe 0.10.35 attempted telemetry during the synthetic check. The pinned release completed the same check without that log.
- **GP-T02 complete.** The four camera regressions passed, and the owner reported that the webcam check passed. No per-pose observations or latency numbers were shared. The full suite passed 25 tests when the owner check was recorded.
- **GP-T03 complete.** `python -m gesturepc` opens Live Monitor in a native window with an explicit camera control, preview, hand landmarks and latency. The UI polls the pipeline's latest preview slot from a Qt timer. Three offscreen tests verified the overlay, status, launch path and camera teardown. All 28 tests passed.
- **GP-T04 complete.** Static features use hand-specific wrist-relative shapes. Two-hand poses also retain relative wrist placement and apparent hand scale. Three averaged bursts must all meet the approved 0.95 pairwise cosine cutoff. Five focused tests and all 33 tests passed. The default minimum of three valid frames per burst is an implementation starting point and needs real capture evaluation.
- **GP-T05 complete.** SQLite stores three versioned templates per gesture and supports renaming. A transaction rejects duplicate names and compares samples against compatible saved gestures. The initial duplicate cutoff is configurable and defaults to the experimental `0.90`. Synthetic near-duplicate and persistence tests passed. Full suite: 36 passed. Webcam tuning remains open.
- **GP-T06 complete.** Gesture Management shares the camera and lets the user select a hand, record, save and rename poses. The UI starts with 750 ms per burst and lets the user recapture an insufficient hold. An inconsistent set restarts all three holds. An offscreen test verified selection, recording, save, and duplicate feedback. Full suite: 37 passed.
- **GP-T07 complete.** Gesture Registration and Gesture Testing are separate tabs. Testing has preview, similarity, rejection feedback, and a session log. The initial matcher cutoff is `0.92` with a `0.03` ambiguity margin pending real-pose calibration. Focused tests covered known, unknown and ambiguous poses plus recognition-only UI. Full suite: 39 passed.
- **Pose comparison regression fixed.** The owner reported that an open palm scored 92% against a saved fist and could not be registered. Similarity now checks joint bends in addition to landmark positions. The correction is derived from existing templates, so saved gestures retain their data. A synthetic fist/open palm regression verified both registration and detection without changing the cutoffs. Full suite: 47 passed. Owner replay remains pending.
- **GP-T08 complete.** A clock-injected trigger enforces the configurable one-second default and fires once until release or loss resets the candidate. Two focused tests passed. Full suite: 41 passed.
- **GP-T09 complete.** The four approved actions and ordered SQLite workflow definitions are implemented. Workflow name comparisons ignore surrounding whitespace and case. Canonical ordered action JSON enforces sequence uniqueness in SQLite. Focused tests passed 4 and the full suite passed 10, including reopen, editing, order, and duplicate rejection.
- **GP-T10 complete.** The workflow runner admits one run, drops competing requests, dispatches in order, reports the first failed step, and observes cancellation between actions. The focused runner suite passed 3 tests and the full suite passed 13. Desktop effects were verified with fake actions.
- **GP-T11 complete.** Disarmed startup, explicit arming, and global stop routing are implemented. Fake Win32 and fake action checks verify registration failure, manual Run with Live off, and emergency cancellation of either workflow source. Focused tests passed 6 and the full suite passed 19. Runtime wiring into the desktop views and physical hotkey verification remain pending.
- **GP-T12 complete.** The owner reported that the Windows action and emergency-stop check passed. Six focused regressions and all 25 tests passed, covering key sequences, input structure size, and recovery from a partial send.
- **GP-T13 complete.** SQLite enforces unique gesture/context bindings and unordered left/right pairs. Foreground context uses the normalized executable path. Exact app matches precede base bindings. Three focused tests verified persistence, precedence and Win32 handle cleanup. Full suite: 44 passed.
- **GP-T14 complete.** Binding-aware arbitration gives a joined pose its own hold and suppresses unbound independent pairs. A simultaneous match for both a two-hand template and an independent pair is treated as ambiguous. The real-store/fake-clock verification passed. Full suite: 45 passed.
- **GP-T15 complete.** Workflow Editor supports ordered steps, edits, and explicit runs while Live is off. Entering Gesture Testing cancels remaining workflow steps and disarms Live. The offscreen editor test verified ordering, worker dispatch, and failure feedback. Full suite: 46 passed.
