"""Linux desktop frontend."""
from pathlib import Path
import sys
import webbrowser

from PyQt6.QtCore import QObject, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
    QDialogButtonBox, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from .bottles import Bottles, BottlesError
from .library import load_profiles, profile_path, save_profiles
from .native import launch_native


class SearchWorker(QObject):
    finished = pyqtSignal()
    results = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, query, provider):
        super().__init__()
        self.query = query
        self.provider = provider

    def run(self):
        try:
            if self.provider == "FLiNG":
                from cheater.providers.fling import FlingProvider
                results = FlingProvider().search(self.query)
            else:
                from cheater.search import search_all
                results = search_all(self.query)
            self.results.emit(results)
        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self.finished.emit()


class ProgramsThread(QThread):
    results = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, backend, bottle, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.bottle = bottle

    def run(self):
        try:
            self.results.emit(self.backend.programs(self.bottle))
        except BottlesError as exc:
            self.error.emit(str(exc))


class ProfileDialog(QDialog):
    def __init__(self, profile, bottles, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit trainer profile")
        layout = QFormLayout(self)
        self.name = QLineEdit(profile["name"])
        self.backend = QComboBox()
        self.backend.addItems(["bottles", "native"])
        self.backend.setCurrentText(profile.get("backend", "bottles"))
        self.executable = QLineEdit(profile["executable"])
        self.bottle = QComboBox()
        self.bottle.setEditable(True)
        self.bottle.addItems(sorted(set(bottles + [profile["bottle"]])))
        self.bottle.setCurrentText(profile["bottle"])
        self.game = QLineEdit(profile.get("game", ""))
        self.game.setPlaceholderText("Optional Bottles program name")
        for label, widget in (("Name", self.name), ("Trainer type", self.backend), ("Trainer path", self.executable),
                              ("Bottle", self.bottle), ("Game program", self.game)):
            layout.addRow(label, widget)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def accept(self):
        required = [self.name.text().strip(), self.executable.text().strip()]
        if self.backend.currentText() == "bottles":
            required.append(self.bottle.currentText().strip())
        if not all(required):
            QMessageBox.warning(self, "Missing fields", "Name and path are required, plus a bottle for Windows trainers.")
            return
        super().accept()

    def profile(self):
        return {"name": self.name.text().strip(), "executable": self.executable.text().strip(),
                "bottle": self.bottle.currentText().strip(), "game": self.game.text().strip(),
                "backend": self.backend.currentText()}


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
        self.programs_thread = None
        self.selected_game = None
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
        self.bottle.currentTextChanged.connect(self.clear_game)
        game_row = QHBoxLayout()
        layout.addLayout(game_row)
        self.game_label = QLabel("Game: none selected")
        game_row.addWidget(self.game_label)
        self.choose_game_button = QPushButton("Choose Bottles program")
        self.choose_game_button.clicked.connect(self.choose_game)
        game_row.addWidget(self.choose_game_button)

        layout.addWidget(QLabel("Trainer profiles"))
        self.trainers = QListWidget()
        layout.addWidget(self.trainers)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        for label, action in (("Add trainer", self.add), ("Add native", self.add_native), ("Edit", self.edit), ("Launch trainer", self.launch), ("Launch game", self.launch_game), ("Remove profile", self.remove)):
            button = QPushButton(label)
            button.clicked.connect(action)
            buttons.addWidget(button)
        self.trainers.itemActivated.connect(lambda _: self.launch())
        layout.addWidget(QLabel("Trainer source search"))
        search = QHBoxLayout()
        layout.addLayout(search)
        self.provider = QComboBox()
        self.provider.addItems(["MrAntiFun", "FLiNG"])
        search.addWidget(self.provider)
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
        self.clear_game()
        self.bottle.clear()
        try:
            backend = Bottles(self.mode.currentText())
            names = backend.bottles()
            self.bottles = backend
            self.bottle.addItems(names)
            self.statusBar().showMessage(f"Found {len(names)} bottles.")
        except BottlesError as exc:
            self.statusBar().showMessage(str(exc))

    def clear_game(self, *_):
        self.selected_game = None
        self.game_label.setText("Game: none selected")

    def choose_game(self):
        bottle = self.bottle.currentText()
        if not self.bottles or not bottle or self.programs_thread:
            self.statusBar().showMessage("Select a bottle first.")
            return
        self.choose_game_button.setEnabled(False)
        self.programs_thread = ProgramsThread(self.bottles, bottle, self)
        self.programs_thread.results.connect(lambda programs: self.select_game(bottle, programs))
        self.programs_thread.error.connect(lambda message: self.statusBar().showMessage(message))
        self.programs_thread.finished.connect(self.programs_finished)
        self.programs_thread.start()
        self.statusBar().showMessage("Loading Bottles programs…")

    def select_game(self, bottle, programs):
        if bottle != self.bottle.currentText():
            return
        if not programs:
            self.statusBar().showMessage("No saved programs in this bottle. Add the game in Bottles first.")
            return
        game, ok = QInputDialog.getItem(self, "Select game", "Bottles program", programs, editable=False)
        if ok and game:
            self.selected_game = (bottle, game)
            self.game_label.setText(f"Game: {game}")
            self.statusBar().showMessage("Game selected. New trainer profiles will remember it.")

    def programs_finished(self):
        self.programs_thread.deleteLater()
        self.programs_thread = None
        self.choose_game_button.setEnabled(True)

    def render(self):
        self.trainers.clear()
        for profile in self.profiles:
            target = profile["bottle"] or "Linux"
            self.trainers.addItem(f"{profile['name']} — {target} ({profile.get('backend', 'bottles')})")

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
            game = self.selected_game[1] if self.selected_game and self.selected_game[0] == bottle else ""
            self.persist(self.profiles + [{"name": name.strip(), "executable": filename, "bottle": bottle, "game": game}])

    def add_native(self):
        filename, _ = QFileDialog.getOpenFileName(self, "Select Linux trainer", str(Path.home()))
        if not filename:
            return
        name, ok = QInputDialog.getText(self, "Trainer name", "Name", text=Path(filename).name)
        if ok and name.strip():
            bottle = self.bottle.currentText()
            game = self.selected_game[1] if self.selected_game and self.selected_game[0] == bottle else ""
            self.persist(self.profiles + [{"name": name.strip(), "executable": filename,
                                          "bottle": bottle, "game": game, "backend": "native"}])

    def edit(self):
        row = self.trainers.currentRow()
        if row < 0:
            return
        dialog = ProfileDialog(self.profiles[row], [self.bottle.itemText(i) for i in range(self.bottle.count())], self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            profiles = self.profiles.copy()
            profiles[row] = dialog.profile()
            self.persist(profiles)

    def launch_game(self):
        row = self.trainers.currentRow()
        if row < 0:
            return
        profile = self.profiles[row]
        if not profile.get("game"):
            QMessageBox.information(self, "Game required", "Edit the profile and enter its Bottles program name.")
            return
        try:
            backend = self.bottles or Bottles(self.mode.currentText())
            backend.launch_program(profile["bottle"], profile["game"])
            self.statusBar().showMessage("Game launch requested through Bottles.")
        except BottlesError as exc:
            QMessageBox.warning(self, "Launch failed", str(exc))

    def launch(self):
        row = self.trainers.currentRow()
        if row < 0:
            return
        profile = self.profiles[row]
        if profile.get("backend", "bottles") == "bottles" and not Path(profile["executable"]).is_file():
            QMessageBox.warning(self, "Missing trainer", profile["executable"])
            return
        try:
            if profile.get("backend", "bottles") == "native":
                launch_native(profile["executable"])
                self.statusBar().showMessage("Native trainer launch requested.")
                return
            backend = self.bottles or Bottles(self.mode.currentText())
            backend.launch(profile["bottle"], profile["executable"])
            self.statusBar().showMessage("Launch requested through Bottles; check Bottles for errors.")
        except (BottlesError, ValueError) as exc:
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
        self.worker = SearchWorker(query, self.provider.currentText())
        self.worker.moveToThread(self.search_thread)
        self.search_thread.started.connect(self.worker.run)
        self.worker.results.connect(self.show_results)
        self.worker.error.connect(lambda message: self.statusBar().showMessage(message))
        self.worker.finished.connect(self.search_thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.search_thread.finished.connect(self.search_finished)
        self.search_thread.start()
        self.statusBar().showMessage(f"Searching {self.provider.currentText()}…")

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
        from urllib.parse import urlparse
        if isinstance(url, str):
            parsed = urlparse(url)
            if parsed.scheme == "https" and parsed.hostname in ("mrantifun.net", "flingtrainer.com", "www.flingtrainer.com"):
                webbrowser.open(url)

    def closeEvent(self, event):
        if (self.search_thread and self.search_thread.isRunning()) or (self.programs_thread and self.programs_thread.isRunning()):
            self.statusBar().showMessage("Wait for the current Bottles or search request to finish before closing.")
            event.ignore()
            return
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    window = ManagerWindow()
    window.show()
    return app.exec()
