"""Linux desktop frontend."""
from pathlib import Path
import sys
import webbrowser

from PyQt6.QtCore import QObject, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from .bottles import Bottles, BottlesError
from .library import load_profiles, profile_path, save_profiles


class SearchWorker(QObject):
    finished = pyqtSignal()
    results = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, query):
        super().__init__()
        self.query = query

    def run(self):
        try:
            from cheater.search import search_all
            self.results.emit(search_all(self.query))
        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self.finished.emit()


class ManagerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Linux Cheat Manager")
        self.resize(760, 480)
        self.path = profile_path()
        self.profiles = []
        self.search_thread = None
        self.worker = None
        self.bottles = None
        try:
            self.profiles = load_profiles(self.path)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Profile error", f"{exc}\nThe existing file will not be overwritten.")
            self.path = None

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        row = QHBoxLayout()
        layout.addLayout(row)
        row.addWidget(QLabel("Bottles backend"))
        self.mode = QComboBox()
        self.mode.addItems(["auto", "native", "flatpak"])
        row.addWidget(self.mode)
        self.refresh_button = QPushButton("Refresh bottles")
        self.refresh_button.clicked.connect(self.refresh)
        row.addWidget(self.refresh_button)
        row.addWidget(QLabel("Bottle"))
        self.bottle = QComboBox()
        row.addWidget(self.bottle)
        self.mode.currentTextChanged.connect(self.refresh)

        layout.addWidget(QLabel("Trainer profiles"))
        self.trainers = QListWidget()
        layout.addWidget(self.trainers)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        for label, action in (("Add trainer", self.add), ("Launch", self.launch), ("Remove profile", self.remove)):
            button = QPushButton(label)
            button.clicked.connect(action)
            buttons.addWidget(button)
        self.trainers.itemActivated.connect(lambda _: self.launch())
        layout.addWidget(QLabel("MrAntiFun search"))
        search = QHBoxLayout()
        layout.addLayout(search)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Game title")
        self.query.returnPressed.connect(self.search)
        search.addWidget(self.query)
        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self.search)
        search.addWidget(self.search_button)
        self.results = QListWidget()
        self.results.itemActivated.connect(self.open_result)
        layout.addWidget(self.results)
        self.statusBar().showMessage("Double-click a search result to open its source page.")
        self.render()
        self.refresh()

    def refresh(self):
        self.bottles = None
        self.bottle.clear()
        try:
            backend = Bottles(self.mode.currentText())
            names = backend.bottles()
            self.bottles = backend
            self.bottle.addItems(names)
            self.statusBar().showMessage(f"Found {len(names)} bottles.")
        except BottlesError as exc:
            self.statusBar().showMessage(str(exc))

    def render(self):
        self.trainers.clear()
        for profile in self.profiles:
            self.trainers.addItem(f"{profile['name']} — {profile['bottle']}")

    def persist(self, profiles):
        if self.path is None:
            QMessageBox.warning(self, "Profile error", "Resolve the existing profile file before saving.")
            return False
        try:
            save_profiles(self.path, profiles)
        except OSError as exc:
            QMessageBox.warning(self, "Save failed", str(exc))
            return False
        self.profiles = profiles
        self.render()
        return True

    def add(self):
        bottle = self.bottle.currentText()
        if not bottle:
            QMessageBox.warning(self, "Bottle required", "Refresh and select the game's bottle first.")
            return
        filename, _ = QFileDialog.getOpenFileName(self, "Select Windows trainer", str(Path.home()), "Executables (*.exe);;All files (*)")
        if not filename:
            return
        name, ok = QInputDialog.getText(self, "Trainer name", "Name", text=Path(filename).stem)
        if ok and name.strip():
            self.persist(self.profiles + [{"name": name.strip(), "executable": filename, "bottle": bottle}])

    def launch(self):
        row = self.trainers.currentRow()
        if row < 0:
            return
        profile = self.profiles[row]
        if not Path(profile["executable"]).is_file():
            QMessageBox.warning(self, "Missing trainer", profile["executable"])
            return
        try:
            backend = self.bottles or Bottles(self.mode.currentText())
            backend.launch(profile["bottle"], profile["executable"])
            self.statusBar().showMessage("Launch requested through Bottles; check Bottles for errors.")
        except BottlesError as exc:
            QMessageBox.warning(self, "Launch failed", str(exc))

    def remove(self):
        row = self.trainers.currentRow()
        if row >= 0:
            self.persist(self.profiles[:row] + self.profiles[row + 1:])

    def search(self):
        query = self.query.text().strip()
        if not query or self.search_thread:
            return
        self.results.clear()
        self.search_button.setEnabled(False)
        self.search_thread = QThread(self)
        self.worker = SearchWorker(query)
        self.worker.moveToThread(self.search_thread)
        self.search_thread.started.connect(self.worker.run)
        self.worker.results.connect(self.show_results)
        self.worker.error.connect(lambda message: self.statusBar().showMessage(message))
        self.worker.finished.connect(self.search_thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.search_thread.finished.connect(self.search_finished)
        self.search_thread.start()
        self.statusBar().showMessage("Searching MrAntiFun…")

    def show_results(self, results):
        for result in results:
            item = QListWidgetItem(f"{result.title} — {result.provider}")
            item.setData(256, result.url)
            self.results.addItem(item)
        self.statusBar().showMessage(f"{len(results)} results. Double-click to open source.")

    def search_finished(self):
        self.search_thread.deleteLater()
        self.search_thread = None
        self.worker = None
        self.search_button.setEnabled(True)

    def open_result(self, item):
        url = item.data(256)
        if isinstance(url, str) and url.startswith("https://mrantifun.net/"):
            webbrowser.open(url)

    def closeEvent(self, event):
        if self.search_thread and self.search_thread.isRunning():
            self.statusBar().showMessage("Wait for the current search to finish before closing.")
            event.ignore()
            return
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    window = ManagerWindow()
    window.show()
    return app.exec()
