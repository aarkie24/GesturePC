# GesturePC

### Context-aware gesture control for Windows 11

<p align="center">
  Record your own hand poses, test how they’re recognized, and use them to run Windows workflows.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-11-0078D4?style=for-the-badge&logo=windows&logoColor=white" alt="Windows 11" />
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11" />
  <img src="https://img.shields.io/badge/PySide6-Qt-41CD52?style=for-the-badge&logo=qt&logoColor=white" alt="PySide6 and Qt" />
  <img src="https://img.shields.io/badge/MediaPipe-Hand%20Landmarker-4285F4?style=for-the-badge&logo=google&logoColor=white" alt="MediaPipe Hand Landmarker" />
</p>

## Overview

**GesturePC** is a Windows 11 desktop app that learns custom static hand poses from your webcam and stores the templates locally. You can record poses for either hand or both hands, check how closely a pose matches a recording, and build ordered workflows from built-in Windows actions.

This README covers the rebuild. The local v1 implementation includes **Integrations**, gesture-triggered **Live** workflows, **Open URL in Chrome**, and gesture-driven cursor control. End-to-end verification on the owner's Windows desktop is pending.

## Features

| View | What you can do |
| --- | --- |
| **Live Monitor** | Start or stop the camera and view up to two hands, landmarks, and tracking latency. |
| **Gesture Registration** | Choose Left hand, Right hand, or Both hands. Record three consistent holds, then name and save the pose. |
| **Gesture Testing** | Check recognized poses, similarity, rejection feedback, and the session log in a recognition-only view. |
| **Workflow Editor** | Arrange actions in order, save a workflow, and run it explicitly with Live off. |
| **Integrations** · local development | Connect one saved pose or a simultaneous left/right pair to one workflow. Optionally limit the binding to a Windows application. |

The built-in workflow actions are **Minimize All Windows**, **Snap Window Left**, **Snap Window Right**, **Media Play/Pause**, and **Open URL in Chrome**. Workflows run one at a time and stop on the first failed action. **Ctrl+Alt+Shift+X** is the emergency stop.

## How It Works

```mermaid
flowchart LR
    Camera[Webcam] --> Landmarks[MediaPipe hand landmarks]
    Landmarks --> Matcher[Static pose matcher]
    Matcher --> Testing[Gesture Testing]
    Matcher -.-> Hold[Live pose hold]
    Hold -.-> Context[Foreground app or base binding]
    Context -.-> Runner[Workflow runner]
    Editor[Workflow Editor] --> Runner
    Runner --> Windows[Windows actions]
```

The matcher compares hand geometry, individual finger bends, and all ten fingertip distances per hand. At least two saved holds must support a match. Weak or ambiguous matches are rejected.

The dashed path shows gesture-triggered Live operation. **Enable Live** arms gesture-triggered actions. A matching pose must be held for one second by default and released before it can fire again. Binding priority is Chrome site, foreground application, then base binding.

## Getting Started

### Prerequisites

- Windows 11
- 64-bit Python 3.11
- Git and a webcam

### 1. Clone and install

Run these commands in PowerShell from the directory where you want the checkout. If you already have a checkout, start from its root and skip the clone.

```powershell
git clone --branch rebuild --single-branch https://github.com/aarkie24/GesturePC.git 'gesture PC'
Set-Location -LiteralPath 'gesture PC'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
```

### 2. Download the hand-tracking model

Download Google’s version 1 Float16 Hand Landmarker and verify it locally. The check verifies the model’s checksum and processes a blank frame with CPU inference.

```powershell
New-Item -ItemType Directory -Force .models | Out-Null
Invoke-WebRequest 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task' -OutFile '.models/hand_landmarker.task'
.\.venv\Scripts\python.exe -m gesturepc --check-tracker '.models/hand_landmarker.task'
```

### 3. Launch the desktop app

```powershell
.\.venv\Scripts\python.exe -m gesturepc
```

In **Live Monitor**, click **Start Camera**. In **Gesture Registration**, select the hand, record three holds, and save the pose. Then open **Gesture Testing** and repeat the pose to see its similarity score and any rejection reason. If the wrong camera opens, relaunch with `--camera-index 1`.

### Chrome workflows and site bindings

The **Open URL in Chrome** action works with an installed copy of Google Chrome. To use a site hostname as a condition for running a workflow, load the bundled extension and register its local host. The steps are in the [Windows v1 checklist](TESTING.md#windows-v1-checklist).

## Tech Stack

| Technology | Purpose |
| --- | --- |
| Python and PySide6 | Application logic and native desktop interface |
| OpenCV and MediaPipe Tasks | Camera capture and hand landmark tracking |
| NumPy | Static pose features and comparisons |
| SQLite | Local gestures, workflows, and bindings |
| Win32 | Desktop actions, foreground-app detection, and emergency hotkey |

## Project Structure

```text
GesturePC/
├── src/gesturepc/
│   ├── adapters/windows/  # Windows input, foreground app, and emergency stop
│   ├── camera/           # Capture, hand tracking, and diagnostics
│   ├── gestures/         # Feature extraction, registration, and matching
│   ├── runtime/          # Live state and execution gating
│   ├── storage/          # SQLite persistence
│   ├── ui/               # Desktop tabs
│   └── workflows/       # Action definitions and workflow runner
├── tests/                # Automated regression tests
├── chrome-extension/     # Local Chrome hostname bridge
└── pyproject.toml        # Package and dependency configuration
```

## Development Roadmap

- [x] Two-hand tracking, static pose registration, and safe gesture testing.
- [x] Workflow Editor, Windows actions including Chrome URL launching, manual runs, and emergency stop.
- [x] Implement foreground-app and Chrome site bindings, cursor movement, and left click.
- [ ] Verify workflows, Chrome context, and raw versus smoothed cursor movement on the owner's Windows desktop.

Recognition can vary with camera angle, lighting, occlusion, and similar poses. Report misrecognition with the intended pose, the detected pose, and the similarity shown in Gesture Testing. See [TASKS.md](TASKS.md) for the full backlog and [PROGRESS.md](PROGRESS.md) for current check results.

## Testing and Documentation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

| File | What it covers |
| --- | --- |
| [AGENTS.md](AGENTS.md) | Development workflow, permissions, and stopping conditions |
| [PRD.md](PRD.md) | Product scope and acceptance criteria |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Module boundaries and data flow |
| [DESIGN.md](DESIGN.md) | Desktop views and user flows |
| [TASKS.md](TASKS.md) | Dependency-ordered backlog |
| [TESTING.md](TESTING.md) | Regression tests and Windows verification |
| [PROGRESS.md](PROGRESS.md) | Implementation status and open decisions |
