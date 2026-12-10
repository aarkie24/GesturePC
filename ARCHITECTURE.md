# GesturePC Architecture

## Baseline and proposed stack

The rebuild baseline has an empty source tree. See [PROGRESS.md](PROGRESS.md) for the inspected revisions and old implementations. The architecture below describes new code.

Use Python, PySide6, OpenCV, MediaPipe Tasks Hand Landmarker, NumPy, SQLite, and Win32 on Windows 11. Begin with CPU inference. Use TypeScript for the later Chrome extension. Runtime and dependency versions, model compatibility, and the distribution path are established in GP-T01.

## Proposed folder structure

```text
gesture PC/
├── pyproject.toml               # Python packaging, dependencies, and pytest configuration
├── src/
│   └── gesturepc/
│       ├── app.py               # Desktop entry point and dependency wiring
│       ├── ui/                  # PySide6 views and signal bridges
│       │   └── qml/             # QML views, sidebar, and shared theme
│       ├── camera/              # Frame capture and MediaPipe hand tracking
│       ├── gestures/            # Features, registration, matching, and trigger arbitration
│       ├── context/             # Foreground-app and Chrome context contracts
│       ├── integrations/        # Gesture bindings and context precedence
│       ├── workflows/           # Action catalog, run admission, and ordered execution
│       ├── runtime/             # Live arming, emergency stop, and cursor control
│       ├── storage/             # SQLite repositories and schema migrations
│       └── adapters/
│           ├── windows/         # Foreground app, desktop input, and global hotkey
│           └── chrome/          # Desktop side of the future Chrome bridge
├── tests/
│   ├── unit/                    # Recognition, timing, and domain rules
│   ├── integration/             # Persistence, routing, and execution safety
│   ├── ui/                      # Offscreen Qt tests
│   └── fixtures/                # Landmark samples and test doubles
└── chrome-extension/            # TypeScript extension for the Chrome milestone
```

The existing Markdown guides stay at the repository root. Add the proposed paths as their tasks need them. The Chrome extension and its desktop adapter belong to the Chrome milestone after foreground-app bindings work.

## QML desktop implementation

`ui/shell.py` embeds the QML sidebar beside the existing PySide6 Widgets pages. `ui/monitor.py` exposes camera and runtime state to the QML Live Monitor and provides the latest composited preview through a `QQuickImageProvider`. The camera pipeline stays on its worker thread. `ui/desktop.py` connects the screen to the existing matcher, context adapters, and workflow runner. Activity is held in memory for the current session.

`ui/gesture_manager.py` connects Gesture Studio to the existing registration logic and `GestureStore`. The QML camera views use separate image providers backed by the same latest frame. Library thumbnails are drawn from saved pose features.

`ui/workflow_editor.py` owns the in-memory workflow draft, saves ordered actions to `WorkflowStore`, and sends explicit saved-workflow runs to `RuntimeController`. QML handles card dragging and parameter entry. The existing Windows app picker handles installed app search and EXE browsing.

`ui/integration_editor.py` exposes saved poses, workflows, and bindings to QML. The QML form collects one trigger, an optional context, and a workflow. `IntegrationStore` validates and persists the binding and resolves runtime precedence.

`ui/gesture_test.py` uses the shared matcher with its diagnostic mode enabled. That mode reports alternative candidates alongside the regular recognition decision. The chart samples scores by camera timestamp and keeps ten seconds of history in memory. Testing Studio receives camera and recognition data only. The desktop disarms Live and requests cancellation of any running workflow on entry.

`ui/cursor_settings.py` backs the QML Settings dialog with the existing per-user `QSettings` keys. It filters compatible gesture choices, applies changes to `CursorController`, and refreshes labels when saved gestures change. Opening Settings disarms Live.

## Module responsibilities

| Boundary | Responsibility |
| --- | --- |
| Desktop UI | PySide6 views send user commands and display camera, recognition, and mode state via queued signals. |
| Capture and tracking | A background pipeline captures frames, runs two-hand inference, and emits timestamped landmark observations with handedness. Bound buffering and prefer recent frames. |
| Registration and recognition | Convert landmarks to features, validate burst averages, compare against compatible templates, and produce scored candidates. Keep camera, Qt, and desktop I/O outside this boundary. |
| Trigger coordination | Use a monotonic clock for hold timing, rearm, and hand arbitration. Turn eligible candidates into discrete trigger events. |
| Context and bindings | At trigger time, consult a Win32 foreground-app adapter and, later, a Chrome site provider. Resolve one integration using GP-06 precedence. |
| Runtime and execution | Own arming, cursor mode, cancellation, and a single workflow admission point shared by manual and Live runs. A worker dispatches ordered actions through a Win32 adapter and checks cancellation before each action. |
| Storage | Persist gestures, ordered workflows, and integrations in separate SQLite relations. Enforce uniqueness in transactions and canonicalize interchangeable pair order before lookup and writes. Keep test session logs in memory. |

## Data flow and safety

```text
Camera → bounded frame buffer → landmarks → features
  ├─ registration → burst validation → gesture storage
  └─ recognition
     ├─ safe test → preview, similarity, and session log
     └─ Live
        ├─ trigger arbitration → context and binding → execution gate
        └─ cursor routing → gated pointer actions

Explicit Workflow Run → workflow admission → ordered action worker
Emergency stop → disarm + cancel execution + exit cursor mode
```

The safe view receives recognition output only. It has no executor or desktop input port. Live gesture and pointer paths require arming. Manual Run admits the selected workflow explicitly even while Live is off and participates in the same single-run and cancellation controls. Serialize admission so simultaneous manual and gesture requests cannot start two workers. Drop busy-time triggers. Cancellation prevents further dispatch and does not undo completed desktop effects.

## Recognition and integration design notes

- Standalone pose features should preserve handedness and useful orientation while normalizing translation and scale. Combined poses need inter-hand geometry so matching can distinguish hands touching from the same shapes held apart. Treat feature details, rejection margins, and tracking recovery as measured design choices.
- Keep transient tracking and trigger state in memory. Store stable IDs for gesture and workflow references. An integration points to either a saved pose or a canonical left/right pair. Derive a comparable sequence from action types and parameters for duplicate workflow detection.
- Reserve the controlling hand's cursor gestures for pointer routing and keep the other hand available to the workflow resolver. Compare absolute position from the thumb-index midpoint with a palm anchor. Evaluate a comfortable camera region and a One Euro filter against raw mapping. Reset filter state on reacquisition and measure jumps before choosing exact resume behavior. [One Euro filter](https://gery.casiez.net/1euro/)
- The Chrome extension sends only the active tab's HTTP(S) hostname to the per-user Native Messaging host. Site rules match exact hostnames. The host publishes a short-lived snapshot keyed to the foreground window. The resolver uses it only while Chrome is foreground and falls back to app or base when the snapshot is absent, stale, or belongs to another window. [Chrome Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging)
- Cursor mode reserves a configurable toggle pose and an optional click pose on one hand. The palm's camera coordinates drive mirrored, absolute desktop movement. The other hand remains available to the workflow router. Pointer dispatch shares the Live stop gate and a camera gap pauses movement while retaining the user's toggle state.
