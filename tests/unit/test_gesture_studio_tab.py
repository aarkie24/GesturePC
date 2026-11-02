"""Unit tests for GestureStudioTab recording lifecycle and save flow."""

from unittest.mock import MagicMock, patch
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from domain.enums import GestureType, Hand, RuntimeMode
from domain.exceptions import DuplicateGestureName
from domain.models import Gesture, GestureSample, RecordingResult
from gestures.recorder import RecorderProgress, RecorderState
from ui.tabs.gesture_studio_tab import GestureStudioTab


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def mock_gesture_service():
    service = MagicMock()
    service.list_gestures.return_value = []
    service.check_static_collisions.return_value = []
    service.check_dynamic_collisions.return_value = []
    return service


@pytest.fixture
def mock_runtime_controller():
    controller = MagicMock()
    controller.current_mode = RuntimeMode.STOPPED
    return controller


def test_recording_completed_resets_recorder(qapp, mock_gesture_service, mock_runtime_controller):
    tab = GestureStudioTab(
        gesture_service=mock_gesture_service,
        runtime_controller=mock_runtime_controller,
    )

    dummy_sample = MagicMock(spec=GestureSample)
    mock_result = RecordingResult(
        gesture_type=GestureType.STATIC,
        hand=Hand.RIGHT,
        samples=(dummy_sample,),
        duration_ms=1000,
        effective_fps=30.0,
        valid=True,
    )

    mock_recorder = MagicMock()
    mock_recorder.get_result.return_value = mock_result
    tab._recorder = mock_recorder

    progress = RecorderProgress(
        state=RecorderState.COMPLETED,
        countdown_remaining_ms=0,
        capture_progress_ratio=1.0,
        quality_hand_present=True,
        quality_hand_still=True,
        feedback_message="Completed!",
    )

    tab._update_recorder_ui(progress)

    # _recorder must be reset to None immediately so subsequent frames do not re-trigger completion
    assert tab._recorder is None
    assert tab._current_recording_result == mock_result
    assert tab.save_box.isEnabled() is True


def test_save_gesture_empty_name(qapp, mock_gesture_service, mock_runtime_controller):
    tab = GestureStudioTab(
        gesture_service=mock_gesture_service,
        runtime_controller=mock_runtime_controller,
    )
    tab._current_recording_result = MagicMock()
    tab._current_recording_result.samples = [MagicMock()]
    tab.txt_gesture_name.setText("   ")

    with patch("PySide6.QtWidgets.QMessageBox.warning") as mock_warn:
        tab._on_save_gesture_clicked(allow_collision=False)
        mock_warn.assert_called_once()
        assert not mock_gesture_service.create_gesture.called


def test_save_gesture_duplicate_name(qapp, mock_gesture_service, mock_runtime_controller):
    tab = GestureStudioTab(
        gesture_service=mock_gesture_service,
        runtime_controller=mock_runtime_controller,
    )
    tab._current_recording_result = MagicMock(
        gesture_type=GestureType.STATIC,
        hand=Hand.RIGHT,
        samples=[MagicMock()],
    )
    tab.txt_gesture_name.setText("Open Palm")
    mock_gesture_service.create_gesture.side_effect = DuplicateGestureName("Already exists")

    with patch("PySide6.QtWidgets.QMessageBox.warning") as mock_warn:
        tab._on_save_gesture_clicked(allow_collision=False)
        mock_warn.assert_called_once()
        assert "Duplicate Gesture Name" in mock_warn.call_args[0][1]


def test_save_gesture_success(qapp, mock_gesture_service, mock_runtime_controller):
    tab = GestureStudioTab(
        gesture_service=mock_gesture_service,
        runtime_controller=mock_runtime_controller,
    )
    tab._current_recording_result = MagicMock(
        gesture_type=GestureType.STATIC,
        hand=Hand.RIGHT,
        samples=[MagicMock()],
    )
    tab.txt_gesture_name.setText("Peace Sign")

    created_gesture = Gesture(
        id=42,
        name="Peace Sign",
        gesture_type=GestureType.STATIC,
        hand=Hand.RIGHT,
        enabled=True,
    )
    mock_gesture_service.create_gesture.return_value = (created_gesture, [])

    with patch("PySide6.QtWidgets.QMessageBox.information") as mock_info:
        tab._on_save_gesture_clicked(allow_collision=False)
        mock_info.assert_called_once()
        assert tab._current_recording_result is None
        assert tab.save_box.isEnabled() is False
        assert tab.txt_gesture_name.text() == ""
