# GesturePC Desktop Design

## Views and controls

| View | Layout and flow |
| --- | --- |
| Live Monitor | Show the camera feed with hand landmarks, the recognized gesture, and the current automation state. Provide explicit **Enable Live** and stop controls. Show when cursor mode is active or waiting for tracking. |
| Gesture Management | Show saved poses and a recording flow with name and **Left hand**, **Right hand**, or **Both hands** selection. Guide the user through three holds and report whether each capture and the final similarity check passed. Give actionable feedback for duplicate names and overly similar poses. |
| Gesture Management safe test | Show the camera feed and a sidebar with the detected gesture, its similarity score, and the session detection log. Mark the view as recognition-only. A score represents similarity to a saved pose. |
| Workflow Management | Show saved workflows and their ordered action steps. Provide an explicit **Run** control for a real manual execution with Live off. Show run state and **Workflow failed** if a step fails. |
| Integrations | Select a saved pose or one recorded pose per hand as a simultaneous pair. Select one workflow and optionally a context. A blank context is the base binding. Explain duplicate binding errors at save time. Add a Chrome site option when that milestone ships. |

## Interaction priorities

Keep Live status visible and distinguish recognition feedback from actual action execution. Separate the camera-based test view from the Workflow Management Run control. The setup flow is to record a pose, verify it safely, create a workflow, and bind the two.

The first release uses functional controls and clear feedback. Detailed visual styling and the UI for configuring tunable settings can be settled during the relevant tasks. See [PRD.md](PRD.md) for behavior and [PROGRESS.md](PROGRESS.md) for unresolved interactions.
