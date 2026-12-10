from unittest.mock import Mock

from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from gesturepc.camera.pipeline import HandLandmarks
from gesturepc.gestures.features import PoseMode, extract_pose
from gesturepc.runtime.cursor import CursorController, CursorSettings
from gesturepc.storage.gestures import GestureStore
from gesturepc.ui.cursor_settings import CursorPreferences, CursorSettingsDialog


def test_qml_cursor_settings_filter_poses_and_restore_preferences(tmp_path):
    app = QApplication.instance() or QApplication(["gesturepc-test", "-platform", "offscreen"])
    store = GestureStore(tmp_path / "gestures.sqlite")
    points = tuple((0.3 + index * 0.004, 0.2 + index * 0.011, 0.0) for index in range(21))
    right_points = tuple((x + 0.4, y, z) for x, y, z in points)
    hands = (HandLandmarks("Left", 1.0, points, points), HandLandmarks("Right", 1.0, right_points, right_points))
    left_shape = extract_pose(hands, PoseMode.LEFT, 160, 100)
    pinch = store.create("Left pinch", PoseMode.LEFT, (left_shape,) * 3)
    click_pose = store.create("Left click", PoseMode.LEFT, (-left_shape,) * 3)
    right_shape = extract_pose(hands, PoseMode.RIGHT, 160, 100)
    right_pose = store.create("Right pinch", PoseMode.RIGHT, (right_shape,) * 3)
    both_shape = extract_pose(hands, PoseMode.BOTH, 160, 100)
    store.create("Two-hand pose", PoseMode.BOTH, (both_shape,) * 3)

    path = str(tmp_path / "preferences.ini")
    saved = QSettings(path, QSettings.Format.IniFormat)
    saved.setValue("cursor/toggle", pinch.id)
    saved.setValue("cursor/click", right_pose.id)
    pointer = Mock()
    dispatch = Mock()
    cursor = CursorController(pointer, dispatch)
    preferences = CursorPreferences(store, cursor, saved)
    parent = QWidget()
    dialog = CursorSettingsDialog(preferences, parent)
    parent.show()
    dialog.open()
    app.processEvents()

    def item(name):
        result = dialog.quick.rootObject().findChild(QQuickItem, name)
        assert result is not None, name
        return result

    def click(name):
        control = item(name)
        center = control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()
        QTest.mouseClick(dialog.quick, Qt.MouseButton.LeftButton, pos=center)

    toggle_picker = item("cursorTogglePicker")
    click_picker = item("cursorClickPicker")
    assert toggle_picker.property("currentValue") == pinch.id
    assert toggle_picker.property("count") == 4  # None and three single-hand poses
    assert click_picker.property("currentValue") == 0
    assert click_picker.property("count") == 2
    assert cursor.settings == CursorSettings(pinch.id, None, PoseMode.LEFT, True)

    click_picker.forceActiveFocus()
    QTest.keyClick(dialog.quick, Qt.Key.Key_Down)
    assert click_picker.property("currentValue") == click_pose.id
    click("cursorSmoothingSwitch")
    assert not item("cursorSmoothingSwitch").property("checked")
    assert cursor.settings == CursorSettings(pinch.id, click_pose.id, PoseMode.LEFT, False)
    click("settingsDone")
    assert not dialog.isVisible()

    saved.sync()
    new_cursor = CursorController(pointer, dispatch)
    CursorPreferences(store, new_cursor, QSettings(path, QSettings.Format.IniFormat))
    assert new_cursor.settings == cursor.settings

    store.rename(pinch.id, "Cursor pinch")
    preferences.reload()
    dialog.open()
    app.processEvents()
    assert toggle_picker.property("currentText") == "Cursor pinch · Left hand"
    toggle_picker.forceActiveFocus()
    QTest.keyClick(dialog.quick, Qt.Key.Key_End)
    assert cursor.settings == CursorSettings(right_pose.id, None, PoseMode.RIGHT, False)
    assert not click_picker.isEnabled()
    QTest.keyClick(dialog.quick, Qt.Key.Key_Home)
    assert cursor.settings is None
    assert saved.value("cursor/toggle", type=int) == 0
    assert saved.value("cursor/click", type=int) == 0
    click("cursorSmoothingSwitch")
    assert item("cursorSmoothingSwitch").property("checked")
    assert saved.value("cursor/smooth", type=bool)

    pointer.move.assert_not_called()
    pointer.click.assert_not_called()
    dispatch.assert_not_called()
    dialog.close()
    parent.close()
