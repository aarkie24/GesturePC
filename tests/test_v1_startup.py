import os
from pathlib import Path
import subprocess
import sys
import textwrap


def test_v1_desktop_boots_without_opening_camera_or_dispatching_actions(tmp_path):
    code = textwrap.dedent("""
        import os
        from contextlib import contextmanager
        from pathlib import Path
        from unittest.mock import Mock

        from PySide6.QtCore import QPointF, QTimer, Qt
        from PySide6.QtTest import QTest
        from gesturepc.ui import desktop

        data = os.environ['GESTUREPC_TEST_DATA']
        desktop.QStandardPaths = Mock()
        desktop.QStandardPaths.writableLocation.return_value = data
        settings = Mock()
        settings.value.side_effect = lambda key, default, **kwargs: (1 if key == 'cursor/toggle' else default)
        desktop.QSettings = Mock(return_value=settings)
        desktop.chrome_state_dir = lambda: Path(data) / 'chrome'
        desktop.foreground_window = lambda: lambda: None
        desktop.ForegroundApplication = lambda: lambda: None
        desktop.WindowsPointer = Mock()
        desktop.WindowsActions = Mock()
        desktop.create_pipeline = Mock(side_effect=AssertionError('Camera opened without permission'))

        @contextmanager
        def stop_hotkey(_, available):
            available(True)
            yield
            available(False)

        desktop.GlobalStopHotkey = stop_hotkey
        shell = desktop.DesktopWindow

        def open_window(*args):
            window = shell(*args)
            def find_item(root, name):
                if root.objectName() == name:
                    return root
                for child in root.childItems():
                    match = find_item(child, name)
                    if match is not None:
                        return match
                return None
            def verify():
                assert [page['name'] for page in window.sidebar_state.pages] == [
                    'Live Monitor', 'Gesture Studio', 'Workflow Studio', 'Integrations', 'Testing Studio',
                ]
                def click_sidebar(name):
                    button = find_item(window.sidebar.rootObject(), name)
                    assert button is not None, name
                    center = button.mapToScene(QPointF(button.width() / 2, button.height() / 2))
                    QTest.mouseClick(window.sidebar, Qt.MouseButton.LeftButton, pos=center.toPoint())
                click_sidebar('plugNavigation')
                assert window.tabs.tabText(window.tabs.currentIndex()) == 'Integrations'
                click_sidebar('monitorNavigation')
                assert window.tabs.currentWidget() is window.tabs.monitor
                window.tabs.monitor.presentation.toggleLive()
                assert window.tabs.monitor.presentation.state['live'] is True
                click_sidebar('settingsButton')
                assert window.settings.isVisible()
                toggle = find_item(window.settings.quick.rootObject(), 'cursorTogglePicker')
                assert toggle.property('currentValue') == 0
                for _ in range(12):
                    if not window.tabs.monitor.presentation.state['live']:
                        break
                    QTest.qWait(25)
                window.settings.close()
                assert window.tabs.monitor.presentation.state['live'] is False
                assert window.tabs.monitor.presentation.state['cursor'] == 'Cursor off'
                desktop.create_pipeline.assert_not_called()
                desktop.WindowsActions.return_value.assert_not_called()
                print('Desktop verified')
            def check():
                try:
                    verify()
                finally:
                    window.close()
            QTimer.singleShot(0, check)
            return window

        desktop.DesktopWindow = open_window
        assert desktop.run_desktop(Path('unused-model'), 0) == 0
    """)
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=12,
        env={**os.environ, "GESTUREPC_TEST_DATA": str(Path(tmp_path)), "QT_QPA_PLATFORM": "offscreen"},
    )
    assert result.returncode == 0 and "Desktop verified" in result.stdout, result.stderr
