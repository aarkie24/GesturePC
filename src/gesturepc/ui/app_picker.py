"""Select a Windows app by name or browse to its executable."""

from collections import Counter
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

from PySide6.QtCore import QTimer, Qt, Signal, Slot
from PySide6.QtWidgets import QComboBox, QCompleter, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from gesturepc.adapters.windows.installed_apps import InstalledApp, list_installed_apps


class AppPicker(QWidget):
    catalog_changed = Signal()

    def __init__(self, load_apps: Callable[[], tuple[InstalledApp, ...]] = list_installed_apps) -> None:
        super().__init__()
        self._load_apps = load_apps
        self._future: Future[tuple[InstalledApp, ...]] | None = None
        self._loaded = False
        self.names: dict[str, str] = {}
        self._timer = QTimer(self, interval=100)
        self._timer.timeout.connect(self._receive_apps)

        self.source = QComboBox()
        self.source.setAccessibleName("App launch method")
        self.source.addItems(["Installed app", "EXE file"])
        self.apps = QComboBox()
        self.apps.setAccessibleName("Installed app name")
        self.apps.setEditable(True)
        self.apps.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.apps.lineEdit().setPlaceholderText("Search installed apps")
        self.apps.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.apps.completer().setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.apps.completer().setFilterMode(Qt.MatchFlag.MatchContains)
        self.refresh = QPushButton("Refresh")
        self.refresh.clicked.connect(self._request_apps)
        self.executable = QLineEdit()
        self.executable.setAccessibleName("Executable path")
        self.executable.setPlaceholderText(r"C:\Games\Game.exe")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.destinations = QStackedWidget()
        for field, button in ((self.apps, self.refresh), (self.executable, browse)):
            panel = QWidget()
            row = QHBoxLayout(panel)
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(field, 1)
            row.addWidget(button)
            self.destinations.addWidget(panel)
        self.source.currentIndexChanged.connect(self._change_source)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(self.source)
        row.addWidget(self.destinations, 1)
        layout.addLayout(row)
        layout.addWidget(self.status)

    def ensure_loaded(self) -> None:
        if not self._loaded and self.source.currentIndex() == 0:
            self._request_apps()

    def parameters(self) -> dict[str, str]:
        if self.source.currentIndex() == 1:
            return {"executable": self.executable.text()}
        index = self.apps.findText(self.apps.currentText().strip(), Qt.MatchFlag.MatchFixedString)
        if index < 0:
            raise ValueError("Select a matching installed app or choose EXE file")
        return {"app_id": self.apps.itemData(index)}

    @Slot(int)
    def _change_source(self, index: int) -> None:
        self.destinations.setCurrentIndex(index)
        self.status.setVisible(index == 0)
        self.ensure_loaded()

    @Slot()
    def _request_apps(self) -> None:
        if self._future is not None:
            return
        self.refresh.setEnabled(False)
        self.status.setText("Loading installed apps…")
        worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="gesturepc-app-picker")
        self._future = worker.submit(self._load_apps)
        worker.shutdown(wait=False)
        self._timer.start()

    @Slot()
    def _receive_apps(self) -> None:
        if self._future is None or not self._future.done():
            return
        future, self._future = self._future, None
        self._timer.stop()
        self.refresh.setEnabled(True)
        self._loaded = True
        try:
            entries = future.result()
        except (OSError, RuntimeError) as error:
            self.status.setText(f"{error}. Choose an EXE file or refresh the list.")
            return
        selected = self.apps.currentData()
        names = Counter(entry.name.casefold() for entry in entries)
        self.apps.clear()
        self.names = {entry.id: entry.name for entry in entries}
        for entry in entries:
            label = f"{entry.name} ({entry.id})" if names[entry.name.casefold()] > 1 else entry.name
            self.apps.addItem(label, entry.id)
        self.apps.setCurrentIndex(self.apps.findData(selected) if selected is not None else -1)
        self.status.setText("" if entries else "Windows returned no apps. Choose an EXE file or refresh the list.")
        self.catalog_changed.emit()

    @Slot()
    def _browse(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(self, "Select an app or game", self.executable.text(), "Windows executables (*.exe)")
        if selected:
            self.executable.setText(selected)
