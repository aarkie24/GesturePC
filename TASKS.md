# GesturePC Development Backlog

Items without a status are **Open**. Follow dependency order. Within each milestone, take the first authorized task whose dependencies are complete. Each task also requires the regression and review steps in [TESTING.md](TESTING.md) and [AGENTS.md](AGENTS.md). Product IDs refer to [PRD.md](PRD.md).

## P0 — Camera and registration

| Task | Depends on | Scope and completion evidence |
| --- | --- | --- |
| GP-T01 | — | **Complete.** Bootstrap Python packaging and pytest. Verify compatible runtime, CPU tracker and model versions on Windows 11, document the chosen setup and entry point, and run the first deterministic smoke test. |
| GP-T02 | GP-T01 | **Complete.** Define landmark observations and deliver two-hand capture with bounded buffering. Fake source tests verify timing, shutdown, and recovery. The owner confirmed the webcam check passed. |
| GP-T03 | GP-T02 | **Complete.** Deliver the Live Monitor preview and landmark overlay. Offscreen UI coverage verifies preview and status updates from a fake source and clean teardown. |
| GP-T04 | GP-T02 | **Complete.** Implement static feature extraction and three-burst validation. Test handedness, inter-hand geometry, invalid frames, and GP-02's cutoff boundary. Record validation evidence for any experimental thresholds. |
| GP-T05 | GP-T04 | **Complete.** Persist and manage gesture templates. Tests prove persistence across reopen and reject duplicate names and compatible near-duplicates. |
| GP-T06 | GP-T03, GP-T05 | **Complete.** Connect Gesture Management recording to the preview and registration service. Verify the handedness selector, three-burst flow, save, and rejection feedback with a fake tracker. |

## P1 — Safe recognition and Windows workflows

| Task | Depends on | Scope and completion evidence |
| --- | --- | --- |
| GP-T07 | GP-T06 | **Complete.** Add the shared static matcher and safe test view. Verify candidate scoring, rejection, and the session log. Prove zero desktop output in the safe path and repeat with a configured integration in GP-T16. |
| GP-T08 | GP-T07 | **Complete.** Implement hold and release state. Use a fake clock to prove one event per hold at the default boundary, release rearm, and reset on a lost candidate. Exercise pair arbitration with real bindings in GP-T14. |
| GP-T09 | GP-T01 | **Complete.** Build the extensible action catalog and ordered workflow storage. Test action validation, order, and canonical duplicate rejection. |
| GP-T10 | GP-T09 | **Complete.** Implement single-run admission, ordered dispatch, failure notification result, and cancellation using fake actions. Prove that overlapping requests never start two workflows and failure stops later steps. |
| GP-T11 | GP-T10 | **Complete.** Implement disarmed startup, explicit arm/disarm, and global stop handling. Verify cancellation of a manual or live run and that stop blocks new desktop actions. Repeat with the cursor in GP-T17. |
| GP-T12 | GP-T11 | **Complete.** Add the Win32 action adapter for the approved catalog. The owner confirmed the desktop actions and emergency-stop check passed. |
| GP-T13 | GP-T05, GP-T09 | **Complete.** Persist integrations and resolve foreground Win32 app → base. Test uniqueness, reversed pairs, multiple contexts pointing to one workflow, and zero execution when no binding matches. |
| GP-T14 | GP-T08, GP-T13 | **Complete.** Resolve combined poses and simultaneous pairs in app context. Verify a second hand can join before firing, the combined candidate starts a fresh hold, and an unbound pair suppresses its singles until only one remains. |
| GP-T15 | GP-T11, GP-T12 | **Complete.** Deliver Workflow Editor editing, explicit manual Run with Live off, and failure feedback. Verify those paths through the visible controls and prove that manual execution shares the same worker. |
| GP-T16 | GP-T12, GP-T14, GP-T15 | **Implemented, awaiting owner Live check.** Deliver the Integrations UI and Live routing. On Windows, use one static gesture for the media example and verify app-specific versus base dispatch. Add the end-to-end regression for a bound gesture producing zero actions in safe testing. |
| GP-T21 | GP-T15 | **Implemented, awaiting owner Chrome launch check.** Save an HTTP or HTTPS URL with a workflow step and launch it in Chrome. Verify explicit Run with Live off, gesture-triggered Run, and a rejected non-web URL. |
| GP-T22 | GP-T15 | **Implemented, awaiting owner launch check.** Select a named app from Windows AppsFolder or choose an existing `.exe`. Verify that saved targets reopen correctly and work in manual and gesture-triggered workflows. |

## P2 — Cursor control

| Task | Depends on | Scope and completion evidence |
| --- | --- | --- |
| GP-T17 | GP-T16 | **Implemented, awaiting owner webcam check.** Add cursor toggle, absolute mapping, tracking-loss pause, automatic recovery, one left click per hold, and free-hand workflow routing. Verify cursor actions stay gated, the stop clears the mode, and camera loss freezes movement. |
| GP-T18 | GP-T17 | **Raw and smoothed modes available, awaiting owner comparison.** Compare raw and filtered mapping on the owner's camera. Record idle jitter, fast motion lag, edge reach, and reacquisition jumps. Record the selected mapping and settings or leave the choice open with evidence. |

## P3 — Chrome context follow-on

| Task | Depends on | Scope and completion evidence |
| --- | --- | --- |
| GP-T19 | GP-T16, GP-T18 | **Implemented, awaiting owner bridge check.** Match exact hostnames, require a fresh snapshot for the current Chrome window, and fall back when site data is unavailable. Demonstrate an extension-to-app context message. |
| GP-T20 | GP-T19 | **Implemented, awaiting owner v1 checklist.** Verify site → app → base priority, absence cases from GP-T19, and the same pose on two Chrome sites. Run the complete v1 regression and owner checklist. |

## Desktop redesign

| Task | Depends on | Scope and completion evidence |
| --- | --- | --- |
| GP-T23 | GP-T03, GP-T15 | **Implemented, awaiting owner review.** Build the approved QML Live Monitor and sidebar. Verify camera and landmark controls, runtime and workflow status, Integrations navigation, and the Settings footer. Review the redesigned screen with the physical camera. |
| GP-T24 | GP-T06, GP-T23 implementation | **Implemented, awaiting owner webcam check.** Build the QML Gesture Studio. Verify the shared preview, one- and two-hand recording, save and rename, duplicate rejection, and cancellation of an interrupted hold. |
| GP-T25 | GP-T15, GP-T23 implementation | **Complete.** Build the QML Workflow Studio with vertical action cards. Verify mouse drag and scrolling, button reorder, parameter editing, save and reopen, and manual failure behavior with fake actions. Keep Integrations in its own view. |
| GP-T26 | GP-T16 implementation, GP-T23 implementation | **Complete.** Build the QML Integrations form. Verify single and pair selection, saved-workflow refresh, base, application and Chrome site binding creation, validation, and duplicate rejection. The physical Chrome setup remains in GP-T19. |
| GP-T27 | GP-T07, GP-T23 implementation | **Implemented, awaiting owner webcam check.** Build QML Testing Studio. Verify tracking and matching latency, scored candidates and rejection reasons, the rolling graph with gaps on tracking loss, and zero desktop dispatch with a valid binding. |
| GP-T28 | GP-T17 implementation, GP-T23 implementation | **Complete.** Style cursor Settings in QML and keep it in the sidebar footer. Verify compatible pose choices, smoothing in either state, automatic persistence, and disarming Live on opening. |
