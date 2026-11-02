# Gesture PC — Milestone Roadmap & Work Breakdown (Milestones 5 – 8)

This document specifies the normative implementation roadmap, architectural deliverables, detailed component breakdowns, safety controls, and definitions of done for **Milestones 5, 6, 7, and 8** of **Gesture PC**, directly derived from [implementationPlan.md](file:///c:/Users/Admin/Desktop/ark/projects/gesturePC%20updated/implementationPlan.md).

---

## Overview of Remaining Milestones

| Milestone | Title | Focus & Core Theme | Key Deliverables | Primary Verification / DoD |
|---|---|---|---|---|
| **M5** | **Workflow Configuration** | Actions, deterministic resolver, and Workflow Studio | Action catalog (SAFE & ELEVATED), `WorkflowService`, `WorkflowResolver`, `WorkflowPreview`, approved apps, `WorkflowStudioTab`, Test "would run" line | Unit & persistence tests; resolver precedence tests; risk acknowledgement gating; UI dry-run tests |
| **M6** | **Live Execution & Safety Architecture** | Windows adapters, execution pipeline, and safety boundaries | Win32 `SendInput` desktop adapter, `ForegroundWindowProvider`, `LiveSink`, `ExecutionDispatcher` (`DROP_WHILE_BUSY`), `WorkflowExecutor`, context binding, watchdog, rate limiting | Stop latency $p95 \le 100\text{ ms}$; at-most-once execution; elevated target handling; harmless live run |
| **M7** | **Complete UI & Onboarding Experience** | Full UI, settings, status indicators, and error flows | Complete tabs (`LiveMonitorTab`, `WorkflowStudioTab`, `SettingsTab`), mode-gated controls (§14.3), onboarding checklist, error banners (§13.3) | UI smoke tests; keyboard navigation; mode gating verified; full settings round-trip |
| **M8** | **Hardening & Release Acceptance** | Robustness, benchmarking, false-trigger runs, and release criteria | $\ge 3\text{ h}$ negative data run, pipeline latency benchmark (§12.1), fresh-profile install test, full verification of AC-01 through AC-14 | All 14 acceptance criteria pass (§17); false trigger $\le 1/\text{hr}$; evaluation report generated |

---

## Milestone 5: Workflow Configuration

### 1. Objective & Scope
Milestone 5 builds the entire workflow authoring, storage, and deterministic resolution layer. It enables users to map recorded gestures to multi-step desktop action sequences, inspect dry-run previews, manage approved application paths, and test "would run" actions safely inside Test mode without executing any live OS commands.

### 2. Architecture & Design Rules
- **Rule R1 (UI Separation):** `ui/` must not import execution internals (`WorkflowExecutor`, `ExecutionDispatcher`, `DesktopActionAdapter`).
- **Rule R2 (Engine Independence):** `gestures/` remains completely unaware of workflows or actions.
- **Port-Based Adapters:** All actions execute against the abstract `DesktopActionAdapter` protocol defined in `domain/ports.py`. In M5, actions are tested against `FakeDesktopActionAdapter`.
- **Pure Deterministic Resolution:** `WorkflowResolver` is a side-effect-free pure function taking `(gesture_id, AppContext, WorkflowSnapshot, settings)`.
- **Defense-in-Depth Validation:** Action parameters are validated at creation time, persistence time, snapshot compilation time, and pre-execution time via Pydantic schemas. Stored strings are never passed to `eval`, `exec`, or shell interpreters.

### 3. Detailed Component Deliverables

#### A. Action Catalog & Registry (`workflows/action_registry.py` & `workflows/actions/`)
Implement 8 strictly typed, allowlisted actions divided into two risk tiers:
- **SAFE Actions (Atomic or Interruptible):**
  1. `window_state`: `state` $\in$ `{maximize, minimize, restore}` (Context-bound).
  2. `snap_window`: `position` $\in$ `{left, right}` (Context-bound).
  3. `media_key`: `key` $\in$ `{play_pause, next, previous, volume_up, volume_down, mute}` (Global).
  4. `scroll`: `direction` $\in$ `{up, down}`, `notches` $\in [1, 10]$ (Context-bound).
  5. `delay`: `ms` $\in [50, 10000]$ (Interruptible by cancellation token; global).
- **ELEVATED Actions (Input Synthesis & Process Launch):**
  6. `send_shortcut`: `keys` (1–4 keys from allowlisted vocabulary: `a-z`, `0-9`, `F1-F12`, arrows, navigation, modifiers `ctrl`, `alt`, `shift`, `win`). Rejects `Ctrl+Alt+Delete`. Requires `confirm_sensitive = True` for sensitive chords (`Alt+F4`, `Win+R`, `Win+X`, `Win+L`, `Ctrl+Shift+Esc`, `Ctrl+W`, `Ctrl+Q`, `Delete`, `Shift+Delete`).
  7. `mouse_click`: `target` relative to `{foreground_window, monitor}` with fractional coordinates `x_frac, y_frac` $\in [0.0, 1.0]$; `button` $\in$ `{left, right, middle}`; `clicks` $\in \{1, 2\}$. Absolute pixel coordinates strictly rejected.
  8. `launch_application`: `app_ref` referencing an approved application id; `args` $\le 5$ strings of $\le 256$ chars.
- **Action Registry (`workflows/action_registry.py`):**
  - Maps `action_type` string to executable action class and Pydantic validation schema.
  - Enforces hard workflow limits (§8.5): $\le 20$ actions per workflow; sum of delays $\le 30000\text{ ms}$; workflow names $\le 64$ characters.

#### B. Approved Applications Management
- Executables must be explicitly allowlisted in Settings / Workflow Studio via file picker.
- Stored in `approved_applications` SQLite table (`id`, `display_name`, `exe_path`, `created_at`).
- Validation: absolute local path (no UNC paths, no relative paths), must exist on disk, must be a file, extension must be `.exe`.
- Deletion protection: Deletion is refused if any workflow references that `app_ref`.

#### C. Workflow Service (`services/workflow_service.py`)
- Provides CRUD operations for workflows and ordered workflow actions.
- Enforces uniqueness: at most one default workflow (`context_app_id` NULL) and at most one per `context_app_id` per gesture.
- Manages risk acknowledgement:
  - If a workflow contains any ELEVATED action, `risk_acknowledged_at` must be set via an explicit user confirmation.
  - Adding, editing, or replacing an ELEVATED action immediately clears `risk_acknowledged_at`.
  - Reordering or editing SAFE actions preserves acknowledgement.

#### D. Deterministic Workflow Resolver (`workflows/workflow_resolver.py`)
Pure function executing the exact precedence hierarchy (§8.3):
1. **Self-Foreground Check:** If `app_id == 'self'` and `suppress_when_self_foreground` is true $\to$ returns `SUPPRESSED_SELF_FOREGROUND`.
2. **Gesture Check:** If gesture is not enabled in `TemplateSnapshot` $\to$ returns `GESTURE_DISABLED`.
3. **App-Specific Match:** If `app_id` is valid and snapshot has an enabled workflow for `(gesture_id, app_id)` $\to$ returns matching app workflow.
4. **Default Fallback:** Else if `use_default_when_no_app_match` is true (default) and an enabled default workflow exists $\to$ returns default workflow.
5. **No Match:** Else returns `NO_WORKFLOW`.

#### E. Dry-Run & Preview Generator (`workflows/workflow_preview.py`)
- Pure function taking `WorkflowDefinition` $\to$ returns validity, ordered human-readable steps, total declared delay, and risk tier summary.
- Generates descriptive text (e.g., `"1. Snap foreground window right (SAFE) -> 2. Delay 150 ms -> 3. Send Ctrl+S (ELEVATED)"`).
- Used by Workflow Studio "Dry Run" and Testing Studio "Would Run" preview.

#### F. Snapshot Service Workflow Compilation (`services/snapshot_service.py`)
- Compiles current database state into immutable `WorkflowSnapshot`.
- **Exclusion Rule:** Any workflow containing an ELEVATED action without `risk_acknowledged_at` is excluded from the snapshot and cannot run in Live mode.

#### G. UI Integration (`ui/tabs/workflow_studio_tab.py` & `ui/tabs/testing_tab.py`)
- **WorkflowStudioTab:**
  - Gesture picker with status badges (disabled, dynamic/static, needs re-recording).
  - Workflow list showing Default workflow and App-specific workflows.
  - Workflow editor: application picker (lists currently running processes + manual typing), enable toggle, action sequence editor.
  - Action card list: Add, remove, reorder (drag/buttons), parameter form validated in real time.
  - Risk acknowledgement banner and checkbox for ELEVATED actions.
  - Interactive "Dry Run" preview panel.
- **TestingTab:**
  - Displays "Would run" preview when a gesture trigger is accepted.
  - Includes *Simulated Foreground Application* selector (`Auto (actual foreground)` vs. selectable app IDs) to test app-specific workflows without leaving the app.

### 4. Milestone 5 Verification & Definition of Done
- [ ] Unit tests for all 8 action validation models (`test_action_registry.py`).
- [ ] Resolver test suite covering default, app-specific, disabled, strict-mode, and self-suppression cases (`test_workflow_resolver.py`).
- [ ] Integration tests verifying SQLite unique constraints and cascade deletions (`test_workflow_persistence.py`).
- [ ] Risk acknowledgement lifecycle tests: editing ELEVATED action clears flag; snapshot excludes unacknowledged workflows.
- [ ] UI smoke tests verifying Workflow Studio editing, dry-run generation, and Testing tab simulation.

---

## Milestone 6: Live Execution & Safety Architecture

### 1. Objective & Scope
Milestone 6 connects recognized triggers to actual Windows OS actions in `LIVE` mode. It builds the Windows input adapter, foreground application inspection, the single-worker `ExecutionDispatcher`, `WorkflowExecutor`, execution watchdog, rate limiter, and the emergency stop mechanism.

### 2. Architecture & Design Rules
- **Safety Boundary (§4):** Live execution is strictly prohibited unless `RuntimeController.mode == LIVE` and `ExecutionGate.is_admitted()` returns true.
- **At-Most-Once Execution (§8.6):** Each accepted trigger produces at most one execution attempt. Failures are never retried automatically.
- **Drop-While-Busy Policy:** If the execution worker is busy running an action sequence, incoming triggers are immediately dropped (`DROPPED_BUSY`).
- **Context Binding & Safety Checks:**
  - Actions that target the foreground window verify that `hwnd` and `pid` have not changed since trigger acceptance. If the user switched windows, execution aborts with `SKIPPED_CONTEXT_CHANGED`.
  - If target process is elevated (admin) and Gesture PC is standard user, aborts with `SKIPPED_ELEVATED_TARGET` (UIPI protection).
- **Hard Execution Watchdogs:**
  - Whole-workflow watchdog: cancels workflows running longer than 60,000 ms (`TIMED_OUT`).
  - Per-action timeout: 5,000 ms for atomic actions.
  - Consecutive failure limit: 3 consecutive failures immediately auto-exits to `STOPPED`.

### 3. Detailed Component Deliverables

#### A. Windows Adapters (`adapters/windows/`)
- `adapters/windows/desktop_actions.py`:
  - Implements `DesktopActionAdapter` protocol using Win32 `SendInput` (`ctypes`).
  - Synthesizes keyboard shortcuts, unicode text, mouse clicks (relative coordinates mapped to monitor/client rects), mouse wheel scrolls, and window states (`ShowWindowAsync`, `SetWindowPos`).
  - Launches approved applications via non-blocking `subprocess.Popen` (without `shell=True`).
- `adapters/windows/foreground_window.py`:
  - Implements `ForegroundWindowProvider`.
  - Calls `GetForegroundWindow`, `GetWindowThreadProcessId`, `QueryFullProcessImageNameW`.
  - Resolves UWP apps hosted by `ApplicationFrameHost.exe` down to child `CoreWindow`.
  - Inspects process token elevation (`OpenProcessToken`, `GetTokenInformation(TokenElevation)`).

#### B. Live Sink (`services/live_sink.py`)
- Receives `RecognitionEvent` only when in `LIVE` mode.
- Requests admission ticket from `ExecutionGate.admit()`.
- Captures current `AppContext` (`hwnd`, `pid`, `app_id`).
- Resolves target workflow via `WorkflowResolver`.
- Enforces rate limiting: $\le 20$ executions per minute.
- Hands admitted request to `ExecutionDispatcher.submit()`.

#### C. Execution Dispatcher (`workflows/execution_dispatcher.py`)
- Maintains a single execution worker thread and a single-slot hand-off mailbox.
- Enforces `DROP_WHILE_BUSY`: if the worker is busy, drops request with `DROPPED_BUSY`.
- Enforces TTL: requests sitting in hand-off $> 1500\text{ ms}$ are dropped as `EXPIRED`.

#### D. Workflow Executor (`workflows/workflow_executor.py`)
- Executes action sequences sequentially on the execution thread:
  1. Validates admission ticket epoch against `ExecutionGate`.
  2. Verifies workflow is enabled in current `WorkflowSnapshot`.
  3. Re-validates all action parameters with the registry.
  4. For each action:
     - Checks `ExecutionGate.is_current()` and `cancellation_token.is_set()`.
     - For context-bound actions before any `launch_application`: verifies foreground window `hwnd` and `pid` are unchanged (`SKIPPED_CONTEXT_CHANGED`).
     - Detects elevated target window (`SKIPPED_ELEVATED_TARGET`).
     - Executes action via `DesktopActionAdapter` with per-action timeout.
     - On failure: halts workflow immediately (Failure policy: `ABORT`).
  5. Enforces whole-workflow watchdog timer (60 s).

#### E. Emergency Stop & Auto-Exit Triggers
- Connects `GlobalHotkeyService` (`Ctrl+Alt+Shift+X`), UI Stop button, Tray Stop, and Overlay Stop:
  - Immediately calls `ExecutionGate.close()`, invalidates epoch, sets `cancellation_token`, and transitions `RuntimeController` to `STOPPED`.
  - In-flight `delay` actions interrupt immediately ($\le 100\text{ ms}$).
- Automatic exits to `STOPPED` (§4.3):
  - Camera disconnect or capture failure.
  - Windows session lock or display sleep (`SessionEventSource`).
  - Rate limit exceeded ($> 20/\text{min}$) or 3 consecutive workflow failures.

#### F. Structured Execution Logging (`services/event_logger.py`)
- Asynchronously logs execution results to SQLite `event_logs` table.
- Logs timestamps, event type, gesture name, workflow name, status (`COMPLETED`, `ABORTED`, `CANCELLED`, `SKIPPED`), duration ms, and error codes.
- Strictly redacts action parameters and window titles.

### 4. Milestone 6 Verification & Definition of Done
- [ ] Emergency stop latency benchmark: hotkey/UI stop $\to$ gate closed $p95 \le 100\text{ ms}$ (`test_stop_behavior.py`).
- [ ] Cancellation test: 1,000 randomized stop interruptions verify zero actions execute after gate closes.
- [ ] Context switch test: changing foreground window aborts subsequent context-bound actions.
- [ ] Elevated target test: prevents input synthesis into admin windows without crashing.
- [ ] Watchdog test: runaway workflows abort at 60 s.
- [ ] Consecutive failure test: 3 failures trigger auto-exit to `STOPPED`.
- [ ] Manual validation: harmless actions (e.g. Volume Up, Window Minimize) run successfully on local desktop in Live mode.

---

## Milestone 7: Complete UI & Onboarding Experience

### 1. Objective & Scope
Milestone 7 polishes the complete user interface into a responsive, accessible, theme-aware application. It implements all tabs, persistent status indicators, control gating across modes, user notifications for all §13.3 error conditions, and a guided first-run onboarding flow.

### 2. Architecture & Design Rules
- **Rule R1 & R4 Enforcement:** UI communicates with services strictly through Qt signals (`QtBridge`) and high-level service facades. No direct database queries, no hardware handles, no execution calls.
- **Mode Gating Table (§14.3):** Controls dynamically enable/disable based on runtime mode (`STOPPED`, `RECORDING`, `TEST`, `LIVE`).
- **Accessible & Resilient:**
  - High contrast, dark/light theme support, minimum 1100 × 700 window size with reflow splitters.
  - Full keyboard navigation with visible focus rectangles.
  - Status indicators always pair color with text and icons (never color alone).
- **Explicit Confirmations:** Entering Live mode, recording while Live, deleting gestures, and overriding collisions require explicit confirmation dialogs naming consequences.

### 3. Detailed Component Deliverables

#### A. Main Window & Persistent Status Bar (`ui/main_window.py`)
- Top-level persistent header:
  - Mode indicator badge: Stopped (grey, ■), Recording (purple, ●), Test (blue, ◆), Live Automation (orange-red, ▶).
  - Camera indicator (green = streaming, red = error, grey = closed).
  - Stop hotkey status indicator.
  - Current foreground application name.
  - Persistent, prominent red **Emergency Stop** button.
- Enforces control gating matrix across all 4 tabs.

#### B. Live Monitor Tab (`ui/tabs/live_monitor_tab.py`)
- Primary operational hub for Live Automation:
  - Big Start / Stop Live Automation toggle with confirmation modal.
  - Live camera preview with toggleable landmark/skeleton overlay.
  - Foreground application monitor showing the workflow that will trigger.
  - Recent executions table with status, duration, and error codes.
  - First-run onboarding readiness checklist:
    1. Camera detected and active.
    2. At least one gesture recorded.
    3. At least one workflow assigned and enabled.
    4. Emergency stop hotkey registered.
  - Warning banners for excluded gestures (unacknowledged risk, needs re-recording).

#### C. Settings Tab (`ui/tabs/settings_tab.py`)
Categorized settings with inline validation, units, Apply/Reset buttons, and "Restore Defaults":
- **Camera Settings:** Device index/backend selector, resolution picker, manual probe button.
- **Recognition Settings:** Tracked hand (`RIGHT`, `LEFT`, `EITHER`), global sensitivity slider (0.5–1.5), advanced timing settings (stable hold duration, cooldown, EMA alpha). Modifying recognition settings resets active trigger state.
- **Workflows Settings:** Default fallback toggle (`use_default_when_no_app_match`), self-foreground suppression toggle, rate limit setting.
- **Safety Settings:** Stop hotkey chord configuration, startup mode (`STOPPED` / `TEST`).
- **Approved Applications:** File picker to add/remove `.exe` paths with dependency checks.
- **Logging & Data:** Log retention days, verbose logging toggle, "Open Data Folder" button, database reset with confirmation.
- **About:** Tracker model hash, application version, build info.

#### D. User Notification & Error Handling System (`ui/notifications.py`)
Implements clear, non-intrusive banner and toast alerts for all §13.3 conditions:
- Camera busy / camera disconnected.
- Tracker model missing or corrupted.
- Stop hotkey registration conflict.
- Skipped actions (admin target window, context changed).
- Session locked auto-exit.

### 4. Milestone 7 Verification & Definition of Done
- [ ] UI smoke tests covering navigation across all 5 tabs (`test_ui_smoke.py`).
- [ ] Control gating test verifying button states in `STOPPED`, `RECORDING`, `TEST`, and `LIVE`.
- [ ] Settings round-trip test: changing settings, applying, restarting app preserves values.
- [ ] Accessibility review: full keyboard navigation across all controls without mouse.
- [ ] Manual UX checklist completed: dialogs, banners, and empty states display correctly.

---

## Milestone 8: Hardening, Evaluation & Release Acceptance

### 1. Objective & Scope
Milestone 8 is the final stabilization, benchmarking, and acceptance testing phase. It subjects the system to extensive negative-data evaluation, measures latency against §12.1 budgets, verifies clean installation on a fresh Windows profile, and confirms that every acceptance criterion in Section 17 is met.

### 2. Detailed Deliverables & Evaluation Protocols

#### A. Recognition Evaluation Protocol (§7.7, AC-04, AC-05, AC-08)
- **Static Gesture Accuracy (AC-04):**
  - $\ge 95\%$ true acceptance over $\ge 50$ attempts per gesture across 3 lighting conditions.
  - Misclassification as another gesture $\le 2\%$. Wilson 95% confidence intervals reported.
- **Dynamic Gesture Accuracy (AC-05):**
  - $\ge 90\%$ true acceptance over $\ge 30$ attempts per dynamic gesture across speed variations.
  - Misclassification $\le 5\%$.
- **False Trigger Benchmark (AC-08):**
  - Zero triggers in $\ge 3\text{ hours}$ of negative continuous video/landmark data (typing, mouse usage, resting hands, conversational gesturing).
  - Live session validation: $\le 1$ false trigger per hour of active computer usage.

#### B. Performance & Latency Verification (§12.1, AC-07)
Benchmark pipeline latency using `tools/benchmark_pipeline.py`:
- Frame processing budget: MediaPipe tracking + feature extraction + matching $\le 33\text{ ms}$ (30 FPS).
- Static trigger latency: $400\text{ ms}$ hold $+ \le 50\text{ ms}$ pipeline $\le 450\text{ ms}$.
- Dynamic trigger latency: motion duration $+ \le 100\text{ ms}$ segmentation/DTW $\le 1200\text{ ms}$.
- Emergency stop latency: hotkey press $\to$ gate closed $p95 \le 100\text{ ms}$ (AC-13).
- UI responsiveness: UI thread stalls $p99 \le 50\text{ ms}$.

#### C. Full Acceptance Criteria Checklist (§17)
Verify and document every criterion:
- **AC-01:** Gesture lifecycle (record, save, rename, re-record, sensitivity, delete cascade).
- **AC-02:** Cold restart snapshot equality for gestures, workflows, and settings.
- **AC-03:** Workflow editing leaves gesture templates and samples unchanged.
- **AC-06:** Held pose produces exactly 1 event; requires release and cooldown before re-firing.
- **AC-09:** Test mode never executes actions (zero adapter calls, import rule verification).
- **AC-10:** Live mode executes at most once per trigger; busy triggers dropped.
- **AC-11:** Workflow resolution deterministic (app-specific beats default, strict toggle verified).
- **AC-12:** Invalid actions rejected; ELEVATED actions require explicit risk acknowledgement.
- **AC-13:** Stop latency $p95 \le 100\text{ ms}$; in-flight work cancelled 100%.
- **AC-14:** Automatic exits (lock, sleep, disconnect, failure limits) transition cleanly to `STOPPED`.

#### D. Release Hardening & Documentation
- Clean-install test on a fresh Windows user profile: verifies default directories, database migrations, model loading, camera initialization.
- Comprehensive user documentation:
  - Updated `README.md` with system requirements, camera setup guide, lighting tips, troubleshooting, and known limitations.
  - Security and threat model disclosures (non-elevation, UIPI limitations, local user boundaries).
- Final benchmark and evaluation artifact reports committed to repository.

### 3. Milestone 8 Definition of Done
- [ ] All 14 Acceptance Criteria (AC-01 through AC-14) pass with automated or recorded evidence.
- [ ] Evaluation benchmark passes: $\ge 95\%$ static, $\ge 90\%$ dynamic, $\le 1$ false trigger/hr.
- [ ] All architecture tests, unit tests, and integration tests pass with zero warnings or leaks.
- [ ] Clean install succeeds on target Windows machine.

---

## Complete Dependency & Sequence Graph (M5 – M8)

```text
┌─────────────────────────────────────────────────────────────┐
│ Milestone 5: Workflow Configuration                         │
│  - Action models & Pydantic registry (SAFE & ELEVATED)      │
│  - WorkflowService, approved applications, risk gating      │
│  - Deterministic WorkflowResolver & dry-run WorkflowPreview │
│  - WorkflowStudioTab & TestingTab "would run" simulator     │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ Milestone 6: Live Execution & Safety Architecture           │
│  - Win32 SendInput desktop adapter & foreground inspector   │
│  - LiveSink & single-worker ExecutionDispatcher (DROP_BUSY) │
│  - WorkflowExecutor: context binding, watchdog, abort-fail  │
│  - Emergency stop integration & automatic exit handlers     │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ Milestone 7: Complete UI & Onboarding Experience            │
│  - Main window persistent status bar & mode gating matrix   │
│  - LiveMonitorTab, onboarding checklist, execution monitor  │
│  - SettingsTab (all categories, validation, device probe)   │
│  - Toast/banner notifications for §13.3 error conditions    │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ Milestone 8: Hardening, Evaluation & Release Acceptance     │
│  - False-trigger negative dataset evaluation (≥ 3 hours)    │
│  - Latency & performance benchmarks against §12.1 budgets   │
│  - Verification of all 14 Acceptance Criteria (AC-01..14)   │
│  - Fresh Windows profile install test & final documentation │
└─────────────────────────────────────────────────────────────┘
```
