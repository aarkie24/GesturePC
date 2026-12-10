# GesturePC Product Requirements

## Product and scope

GesturePC is a personal Windows 11 desktop application for the owner, with source shared on GitHub. A reusable webcam gesture can trigger different workflows according to the current application. The first end-to-end example is a static pose that toggles media playback. Camera processing stays local. Measure background performance on the owner's i7-13650HX laptop with an RTX 3050 Laptop GPU and 16 GB of RAM.

Build static registration and safe recognition first, then Windows workflows and app bindings, cursor control, and basic Chrome site context as a follow-on v1 milestone. The desktop flows are specified in [DESIGN.md](DESIGN.md).

## Requirements and acceptance criteria

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| GP-01 | Preview local hand tracking. | Live Monitor shows a camera preview and landmarks for up to two hands. The owner exercises angled poses, overlap, crossing hands, and loss followed by reacquisition. Report observed failures, latency, and background resource use. |
| GP-02 | Register and manage reusable static poses. | Select Left hand, Right hand, or Both hands. Record three separate holds, average each valid burst, and save only when all three pairwise cosine similarities are at least `0.95`. A single-hand pose only matches its recorded hand. Reject duplicate names and poses deemed too similar to a compatible saved gesture. |
| GP-03 | Trigger each deliberate pose once. | Start with a configurable `1 second` hold. Give a second hand time to join. A qualifying combined pose or bound pair starts its own hold and takes priority over its constituent single candidate. If both independent poses appear with no matching pair binding, neither fires and the remaining single must hold from the start. A held pose fires once and requires release to rearm. |
| GP-04 | Provide a safe recognition test. | Show the camera, tracking status, latency, detected gesture, candidate scores and rejection reasons, a live score graph, and a session log that may reset on restart or crash. Use the same recognizer as Live and keep **Workflows disabled** visible. With a valid binding present, a recognition test produces zero workflow executions, cursor moves, or clicks. |
| GP-05 | Create and run ordered workflows. | Support minimize all windows, snap the active window left, snap it right, media play/pause, opening a provided HTTP or HTTPS URL in Chrome, and launching an app by installed name or selected `.exe`. Verify the action sequence and reject a duplicate name or identical ordered action types and parameters. An explicit manual Run works with Live off. Execute one workflow at a time, stop at the first failure and display **Workflow failed**, and discard busy-time triggers so a fresh pose is required after completion. |
| GP-06 | Bind gestures and resolve context. | Bind a single-hand pose, a saved two-hand pose, or an unordered pair of one saved pose per hand to exactly one workflow with optional context. Store gestures, workflows, and integrations separately. Reject a duplicate trigger/context combination, including a reversed pair. At trigger time choose the first match in Chrome site → foreground app → base order. No match produces zero executions. Verify app → base behavior before adding site matching. |
| GP-07 | Make activation and stop deliberate. | Startup is disarmed. **Enable Live** permits gesture execution. A global emergency stop disarms Live and exits cursor mode. It cancels both manual and live runs by preventing dispatch of further steps. A step already sent to Windows may have taken effect. |
| GP-08 | Provide gesture-driven cursor control. | A pinch or OK pose toggles mode. Map the controlling hand's camera X/Y to screen X/Y. A separate pose gives one left click on its first accepted frame and must be released to rearm. Freeze movement on tracking loss, keep the toggle on, and resume automatically after reacquisition. The other hand can still trigger a workflow. Verify movement, edge reach, click rearm, and recovery on the owner's machine. |
| GP-09 | Add basic site context for Chrome. | With Chrome foreground, verify that the same pose can resolve differently on two configured sites and that the applicable app or base context is usable when there is no applicable site binding. Verify that other browsers use app or base context. |

## Deferred scope

Dynamic gestures, dragging and mouse-button hold, college-portal sign-in, multiple workflows per integration in series or parallel, context for other browsers, predictive workspace preparation, usage learning, and broader screen understanding. Revisit n8n after built-in workflows work. An authenticated webhook is an optional future action.

Open decisions and candidate experiments are tracked in [PROGRESS.md](PROGRESS.md). [TESTING.md](TESTING.md) defines the verification procedures and evidence.
