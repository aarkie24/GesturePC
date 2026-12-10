# GesturePC

GesturePC is a Windows 11 hobby project for controlling desktop workflows with custom hand poses. A pose can run a different workflow depending on the foreground application. Basic Chrome site context follows the app-level milestone.

## Setup and current status

Clone the rebuild branch with Git:

```powershell
git clone --branch rebuild --single-branch https://github.com/aarkie24/GesturePC.git 'gesture PC'
Set-Location -LiteralPath 'gesture PC'
```

For local development, use 64-bit Python 3.11 on Windows 11:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\.venv\Scripts\python.exe -m gesturepc --help
.\.venv\Scripts\python.exe -m pytest -q
```

After preparing the model below, launch the desktop app with `.\.venv\Scripts\python.exe -m gesturepc` and click **Start Camera** in Live Monitor. The camera starts only on request.

To verify the CPU tracker without opening the webcam, download Google's version 1 Float16 hand landmarker to the ignored `.models` directory and run:

```powershell
New-Item -ItemType Directory -Force .models | Out-Null
Invoke-WebRequest 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task' -OutFile '.models/hand_landmarker.task'
.\.venv\Scripts\python.exe -m gesturepc --check-tracker '.models/hand_landmarker.task'
```

The check verifies the model checksum and processes one synthetic blank frame. See [PROGRESS.md](PROGRESS.md) for currently implemented features and pending webcam checks.

## Documentation

| File | Start here for |
| --- | --- |
| [AGENTS.md](AGENTS.md) | Development loop, permissions, and stop conditions |
| [PRD.md](PRD.md) | Product scope and acceptance criteria |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Module boundaries, proposed stack, and data flow |
| [TASKS.md](TASKS.md) | Ordered backlog and task completion evidence |
| [TESTING.md](TESTING.md) | Regression suite and owner verification |
| [PROGRESS.md](PROGRESS.md) | Rebuild baseline, source decisions, and open questions |
| [DESIGN.md](DESIGN.md) | Desktop views and user flows |
