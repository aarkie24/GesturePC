import subprocess
import sys


def test_module_entry_point_prints_help_without_camera():
    result = subprocess.run(
        [sys.executable, "-m", "gesturepc", "--help"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert "GesturePC development tools" in result.stdout
    assert "--check-tracker" in result.stdout


def test_tracker_check_reports_invalid_model(tmp_path):
    invalid_model = tmp_path / "invalid.task"
    invalid_model.write_bytes(b"invalid model")

    result = subprocess.run(
        [sys.executable, "-m", "gesturepc", "--check-tracker", str(invalid_model)],
        capture_output=True,
        text=True,
        timeout=15,
    )

    assert result.returncode == 1
    assert "Unexpected hand landmarker SHA-256" in result.stderr
