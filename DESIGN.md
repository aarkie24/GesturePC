# GesturePC Desktop Design

## Views and controls

| View | Layout and flow |
| --- | --- |
| Live Monitor | Give most of the space to the camera and its landmark toggle. Keep **Enable Live** and **Stop automation** in the header. Show the detected gesture, active app or Chrome site, and last workflow with its run state beside the preview. Show cursor state and recent session events below it. |
| Gesture Studio | Put the saved gesture library and landmark thumbnails on the left, with camera and registration controls on the right. Let the user name a pose and choose **Left hand**, **Right hand**, or **Both hands**. Show progress through three holds, registration feedback, and duplicate errors. At narrow widths, stack the library below the recording controls. |
| Testing Studio | Put the shared camera preview and tracking and matching latency alongside scored candidates and rejection reasons. Show the last 10 seconds of top similarity beside the session detection log. Keep **Workflows disabled** visible while the view scrolls. |
| Workflow Studio | Put saved workflows beside a vertical action builder. Reorder cards by dragging their handles or using the move buttons. Edit action parameters in a dialog. **Run saved** explicitly runs the persisted sequence with Live off. Show run state and **Workflow failed** if a step fails. |
| Integrations | Put saved bindings beside the creation form. Choose a single saved pose or a simultaneous pair with one pose per hand. Select one saved workflow and choose **No context**, **Windows app**, or **Chrome site**. Showing the matching context field and duplicate errors keeps the choice clear. |
| Settings | Open the cursor settings dialog from the sidebar footer. Let the user choose a single-hand toggle pose and an optional different pose from the same hand for left-click. Save each change to the poses or smoothing switch immediately. |

## Interaction priorities

The permanent sidebar opens **Live Monitor**, **Gesture Studio**, **Workflow Studio**, **Integrations**, and **Testing Studio**. **Settings** lives in the footer and holds the three cursor controls. The setup flow is to record a pose, verify it safely, create a workflow, and bind the two.

The QML views and sidebar use the approved charcoal surfaces, subtle borders, and violet controls. Use green for success, amber for warnings, and red for failures. See [PRD.md](PRD.md) for behavior.
