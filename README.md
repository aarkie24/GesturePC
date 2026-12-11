# GesturePC

Control your Windows desktop with hand poses you record yourself. The same pose can pause music anywhere, snap a window in one app, or open a different workflow on a particular Chrome site. GesturePC tracks your hands locally through a webcam and starts with **Live off**.

![Windows 11](https://img.shields.io/badge/Windows-11-0078D4?style=flat-square)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
![PySide6 / QML](https://img.shields.io/badge/PySide6-QML-287B53?style=flat-square&logo=qt&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-087F8C?style=flat-square&logo=mediapipe&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-315C80?style=flat-square&logo=sqlite&logoColor=white)

[![Download GesturePC.exe for Windows 11 x64](https://img.shields.io/badge/Download_GesturePC.exe-Windows_11_x64-6549CB?style=for-the-badge)](https://github.com/aarkie24/GesturePC/releases/latest/download/GesturePC.exe)

Double-click **GesturePC.exe** to start. Python, the tracking model, and all required libraries are included. [Release notes](https://github.com/aarkie24/GesturePC/releases/latest)

[Screenshots](#screenshots) · [Quick start](#quick-start) · [Try a gesture](#try-a-gesture) · [How it works](#how-it-works) · [Cursor control](#cursor-control) · [Project status](#project-status)

## Screenshots

**Live Monitor** shows the recognized pose, active app or site, and most recent workflow. These screenshots use sample gestures and simulated camera input. Select any image to view it full size.

[![Live Monitor recognizing an open palm and showing a completed media workflow](docs/screenshots/live-monitor.png)](docs/screenshots/live-monitor.png)

| Gesture Studio | Workflow Studio |
| :--- | :--- |
| [![Saved hand poses and three-hold registration](docs/screenshots/gesture-studio.png)](docs/screenshots/gesture-studio.png) | [![Study session workflow with three ordered action cards](docs/screenshots/workflow-studio.png)](docs/screenshots/workflow-studio.png) |
| **Integrations** | **Testing Studio** |
| [![A peace sign linked to an Open YouTube workflow](docs/screenshots/integrations.png)](docs/screenshots/integrations.png) | [![Gesture candidates and a live similarity graph with workflows disabled](docs/screenshots/testing-studio.png)](docs/screenshots/testing-studio.png) |

<details>
<summary><strong>Settings</strong> — cursor gestures and smoothing</summary>

[![Cursor settings with Point to toggle, Fist to click, and smoothing enabled](docs/screenshots/settings.png)](docs/screenshots/settings.png)

</details>

## Quick start

For the standalone app, [download GesturePC.exe](https://github.com/aarkie24/GesturePC/releases/latest/download/GesturePC.exe), launch it, and [try your first gesture](#try-a-gesture).

### Run from source

You'll need Windows 11, a webcam, Git, and 64-bit Python 3.11. In PowerShell, clone the repository and install GesturePC into a virtual environment. If you already have the project, start at the repository root and skip the first two commands.

```powershell
git clone https://github.com/aarkie24/GesturePC.git
cd GesturePC
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
```

Download the hand-tracking model once. The check verifies its checksum and runs a test frame before you open the camera.

```powershell
New-Item -ItemType Directory -Force .models | Out-Null
Invoke-WebRequest 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task' -OutFile '.models/hand_landmarker.task'
.\.venv\Scripts\python.exe -m gesturepc --check-tracker '.models/hand_landmarker.task'
```

Launch the desktop UI from the repository root with this command on each visit. If the wrong webcam opens, append `--camera-index 1` to try the next device.

```powershell
.\.venv\Scripts\python.exe -m gesturepc
```

## Try a gesture

1. In **Live Monitor**, select **Start camera**. Keep Live off while setting up.
2. Open **Gesture Studio**, choose your left hand, right hand, or both hands, and record three consistent holds of a static pose. Name and save it.
3. In **Testing Studio**, try the pose and then a similar one. Watch the candidate scores, rejection reasons, tracking latency, and rolling score graph. Workflows are disabled here.
4. In **Workflow Studio**, create a workflow with **Media Play/Pause** and save it. With music playing, choose **Run saved** to try the action manually.
5. In **Integrations**, select your pose, choose **No context**, and link the saved workflow. Return to **Live Monitor**, select **Enable Live**, and hold the pose for one second. Release it before triggering it again.

**Emergency stop:** Press **Ctrl+Alt+Shift+X** to disarm Live and cancel remaining workflow steps. Leaving Live Monitor also disarms gesture-triggered automation.

## How it works

```mermaid
flowchart TD
    camera["Webcam"] --> tracker["MediaPipe hand landmarks"]
    tracker --> matcher["Static pose matcher"]
    poses[("Saved poses")] --> matcher
    matcher --> testing["Testing Studio<br/>Scores and tracking only"]
    matcher -->|Live enabled| live["Live Monitor"]
    live --> cursor["Cursor control<br/>Move pointer or click"]
    live --> binding["Resolve gesture binding<br/>Chrome site → Windows app → base"]
    binding -->|Stable hold| runner["Workflow runner"]
    manual["Workflow Studio"] -->|Run saved| runner
    runner --> actions["Windows actions in order"]
```

Changing the foreground app or Chrome site restarts the workflow hold. Cursor clicks have their own timing and fire on recognition.

## Workflows and context

Build an ordered sequence by dragging action cards in Workflow Studio. GesturePC runs one workflow at a time and stops the sequence at the first failed step.

| Action | Result |
| --- | --- |
| Media Play/Pause | Toggle playback in the active media session. |
| Minimize All Windows | Show the desktop. |
| Snap Window Left / Right | Snap the foreground window to the chosen side. |
| Open URL in Chrome | Open an HTTP or HTTPS address in an installed copy of Chrome. |
| Launch App | Search installed Windows apps by name, or browse to a game or desktop app's `.exe`. |

Integrations can use a single registered pose (including a two-hand shape like a heart) or a pair of separately registered left- and right-hand poses held together. For a given trigger, GesturePC tries the **exact Chrome hostname**, then the **foreground Windows app**, then the **base binding**. For example, a palm can pause music by default and snap a window only when a specific editor is focused.

Chrome site bindings require the bundled extension and its per-user native host. Opening a URL works with Chrome alone. [Set up Chrome site context](TESTING.md#set-up-chrome-site-context)

## Cursor control

Open **Settings** in the sidebar footer. Pick a single-hand pose to toggle cursor mode, optionally assign a different pose on the same hand to left-click, and choose whether to smooth movement. In Live Monitor, enable Live and hold the toggle pose to start moving the pointer with that hand.

A left click fires **as soon as the click pose is recognized**, once per hold. Tracking loss pauses movement immediately. Movement resumes when the controlling hand comes back into view, and your free hand can still trigger workflows.

## Project status

The desktop UI, static-pose recognition, workflow builder, context bindings, and cursor controls are implemented. The automated suite passes **77 Python tests and one Chrome extension test**. The owner has verified the initial webcam, Windows action, and emergency-stop checks. The full Windows checklist remains open, including Chrome site switching, raw versus smoothed cursor behavior, and physical webcam review of the QML screens. [Verification checklist](TESTING.md#windows-v1-checklist) · [Progress log](PROGRESS.md)

Run the regression suite from the repository root (Node.js is needed for the extension test).

```powershell
.\.venv\Scripts\python.exe -m pytest -q
node --test chrome-extension/background.test.cjs
```

## Developer guide

| To understand… | Read |
| --- | --- |
| Product scope and desktop interactions | [Requirements](PRD.md) · [Design](DESIGN.md) |
| Recognition, runtime, storage, and Windows adapters | [Architecture and folder structure](ARCHITECTURE.md) |
| Current work and remaining acceptance checks | [Backlog](TASKS.md) · [Progress](PROGRESS.md) |
| How to make and verify a change | [Development instructions](AGENTS.md) · [Testing](TESTING.md) |
