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

        from PySide6.QtCore import QTimer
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
        tabs = desktop.DesktopTabs

        def open_tabs(*args):
            window = tabs(*args)
            def check():
                assert [window.tabText(index) for index in range(window.count())] == [
                    'Live Monitor', 'Gesture Registration', 'Gesture Testing', 'Workflow Editor', 'Integrations',
                ]
                assert window.monitor.automation_status.text() == 'Live off'
                assert window.monitor.cursor_status.text() == 'Cursor off'
                assert window.monitor.cursor_toggle.currentData() == 0
                desktop.create_pipeline.assert_not_called()
                desktop.WindowsActions.return_value.assert_not_called()
                print('Desktop verified')
                window.close()
            QTimer.singleShot(0, check)
            return window

        desktop.DesktopTabs = open_tabs
        assert desktop.run_desktop(Path('unused-model'), 0) == 0
    """)
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=12,
        env={**os.environ, "GESTUREPC_TEST_DATA": str(Path(tmp_path)), "QT_QPA_PLATFORM": "offscreen"},
    )
    assert result.returncode == 0 and "Desktop verified" in result.stdout, result.stderr
