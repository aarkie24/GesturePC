$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '../..')
try {
    $python = '.\.venv\Scripts\python.exe'
    $model = '.models/hand_landmarker.task'
    & $python -m gesturepc --check-tracker $model
    if ($LASTEXITCODE -ne 0) { throw 'Hand tracking model check failed.' }
    & $python -m PyInstaller --onefile --windowed --noupx --name GesturePC `
        --specpath build --paths src --collect-data gesturepc `
        --hidden-import mediapipe.tasks.c --collect-binaries mediapipe `
        --add-data "../${model}:." packaging/windows/launcher.py
    if ($LASTEXITCODE -ne 0) { throw 'Packaging failed.' }
    $exe = (Resolve-Path 'dist/GesturePC.exe').Path
    $check = Start-Process -FilePath $exe -ArgumentList '--self-test' -WorkingDirectory $env:TEMP -WindowStyle Hidden -PassThru -Wait
    if ($check.ExitCode -ne 0) { throw "Packaged self-test failed ($($check.ExitCode))." }
    Get-FileHash -Algorithm SHA256 $exe
} finally {
    Pop-Location
}
