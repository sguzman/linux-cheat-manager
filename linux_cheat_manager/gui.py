"""Linux desktop frontend."""
from pathlib import Path
import sys
from urllib.parse import urlparse

from PyQt6.QtCore import QObject, QThread, QTimer, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
    QDialogButtonBox, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMenu, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from .bottles import Bottles, BottlesError
from .library import load_profiles, profile_path, save_profiles
from .native import launch_native
from . import steam
from . import downloads
from .i18n import set_language, tr
from .settings import apply_theme, load_settings, save_settings, settings_path


def source_url(value):
    """Accept only HTTPS links to supported trainer sources."""
    if not isinstance(value, str):
        return None
    try:
        parsed = urlparse(value)
        if (parsed.scheme == "https" and parsed.hostname in (
                "flingtrainer.com", "www.flingtrainer.com",
                "xiaoxingjie.com", "www.xiaoxingjie.com")
                and not parsed.username and not parsed.password
                and parsed.port in (None, 443)):
            return value
    except ValueError:
        pass
    return None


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
            from cheater.search import search_providers
            for batch in search_providers(self.query, self.provider):
                self.results.emit(batch)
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


class TaskThread(QThread):
    result = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, function, parent=None):
        super().__init__(parent)
        self.function = function

    def run(self):
        try:
            self.result.emit(self.function())
        except Exception as exc:
            self.error.emit(str(exc))


class SettingsDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Settings"))
        layout = QFormLayout(self)
        self.fields = {}
        for key, label, options in (
            ("theme", "Theme", ["system", "light", "dark"]),
            ("language", "Language", ["en", "zh_CN", "zh_TW"]),
            ("bottles_mode", "Bottles backend", ["auto", "native", "flatpak"]),
        ):
            if options:
                widget = QComboBox()
                widget.addItems(options)
                widget.setCurrentText(settings[key])
            else:
                widget = QLineEdit(settings[key])
            self.fields[key] = widget
            layout.addRow(tr(label), widget)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def values(self):
        return {key: widget.currentText() if isinstance(widget, QComboBox) else widget.text().strip()
                for key, widget in self.fields.items()}


class ProfileDialog(QDialog):
    def __init__(self, profile, bottles, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Edit trainer profile"))
        layout = QFormLayout(self)
        self.name = QLineEdit(profile["name"])
        self.backend = QComboBox()
        self.backend.addItems(["bottles", "steam", "native"])
        self.backend.setCurrentText(profile.get("backend", "bottles"))
        self.executable = QLineEdit(profile["executable"])
        self.bottle = QComboBox()
        self.bottle.setEditable(True)
        self.bottle.addItems(sorted(set(bottles + [profile["bottle"]])))
        self.bottle.setCurrentText(profile["bottle"])
        self.steam_appid = QLineEdit(profile.get("steam_appid", ""))
        self.steam_appid.setPlaceholderText("Steam App ID")
        self.game = QLineEdit(profile.get("game", ""))
        self.game.setPlaceholderText(tr("Optional Bottles program name"))
        for label, widget in (("Name", self.name), ("Trainer type", self.backend), ("Trainer path", self.executable),
                              ("Bottle", self.bottle), ("Steam App ID", self.steam_appid), ("Game program", self.game)):
            layout.addRow(tr(label), widget)
        self.auto_update = QCheckBox(tr("Auto-update latest FLiNG version"))
        self.auto_update.setChecked(profile.get("auto_update", False))
        self.auto_update.setEnabled(bool(profile.get("latest") and profile.get("source_page")))
        layout.addRow(self.auto_update)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def accept(self):
        required = [self.name.text().strip(), self.executable.text().strip()]
        if self.backend.currentText() == "bottles":
            required.append(self.bottle.currentText().strip())
        if self.backend.currentText() == "steam":
            if not self.steam_appid.text().strip().isdigit():
                QMessageBox.warning(self, tr("Missing fields"), "Enter a valid Steam App ID.")
                return
        if not all(required):
            QMessageBox.warning(self, tr("Missing fields"), tr("Name and path are required, plus a bottle for Windows trainers."))
            return
        super().accept()

    def profile(self):
        return {"name": self.name.text().strip(), "executable": self.executable.text().strip(),
                "bottle": self.bottle.currentText().strip(), "game": self.game.text().strip(),
                "backend": self.backend.currentText(), "steam_appid": self.steam_appid.text().strip(),
                "auto_update": self.auto_update.isChecked()}


class ManagerWindow(QMainWindow):
    def __init__(self, settings=None):
        super().__init__()
        self.settings = settings or load_settings(settings_path())
        self.task_thread = None
        self.task_result = None
        self.task_error = None
        self.task_callback = None
        self.task_quiet = False
        self.steam_launches = []
        self.last_launch_log = None
        self.launch_monitor = QTimer(self)
        self.launch_monitor.setInterval(1000)
        self.launch_monitor.timeout.connect(self.check_steam_launches)
        self.setWindowTitle(tr("Linux Cheat Manager"))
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
            QMessageBox.warning(self, tr("Profile error"), f"{exc}\nThe existing file will not be overwritten.")
            self.path = None

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        target_row = QHBoxLayout()
        layout.addLayout(target_row)
        target_row.addWidget(QLabel(tr("Launch target")))
        self.target = QComboBox()
        self.target.addItems(["Bottles", "Steam/Proton"])
        target_row.addWidget(self.target)
        self.steam_games = {}
        self.steam_panel = QWidget()
        steam_row = QHBoxLayout(self.steam_panel)
        steam_row.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.steam_panel)
        steam_row.addWidget(QLabel(tr("Steam game")))
        self.steam_game = QComboBox()
        steam_row.addWidget(self.steam_game)
        steam_refresh = QPushButton(tr("Refresh Steam games"))
        steam_refresh.clicked.connect(self.refresh_steam)
        steam_row.addWidget(steam_refresh)
        self.steam_panel.hide()
        self.bottle_panel = QWidget()
        row = QHBoxLayout(self.bottle_panel)
        row.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.bottle_panel)
        row.addWidget(QLabel(tr("Bottles backend")))
        self.mode = QComboBox()
        self.mode.addItems(["auto", "native", "flatpak"])
        self.mode.setCurrentText(self.settings["bottles_mode"])
        row.addWidget(self.mode)
        self.refresh_button = QPushButton(tr("Refresh bottles"))
        self.refresh_button.clicked.connect(self.refresh)
        row.addWidget(self.refresh_button)
        row.addWidget(QLabel(tr("Bottle")))
        self.bottle = QComboBox()
        row.addWidget(self.bottle)
        settings_button = QPushButton(tr("Settings"))
        settings_button.clicked.connect(self.open_settings)
        row.addWidget(settings_button)
        self.mode.currentTextChanged.connect(self.refresh)
        self.bottle.currentTextChanged.connect(self.clear_game)
        self.target.currentTextChanged.connect(self.change_target)
        game_row = QHBoxLayout()
        layout.addLayout(game_row)
        self.game_label = QLabel(tr("Game: none selected"))
        game_row.addWidget(self.game_label)
        self.choose_game_button = QPushButton(tr("Choose Bottles program"))
        self.choose_game_button.clicked.connect(self.choose_game)
        game_row.addWidget(self.choose_game_button)

        layout.addWidget(QLabel(tr("Trainer profiles")))
        self.trainers = QListWidget()
        layout.addWidget(self.trainers)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        for label, action in (("Add trainer", self.add), ("Add native", self.add_native), ("Edit", self.edit), ("Launch trainer", self.launch), ("Launch game", self.launch_game), ("Remove profile", self.remove)):
            button = QPushButton(tr(label))
            button.clicked.connect(action)
            buttons.addWidget(button)
        self.trainers.itemActivated.connect(lambda _: self.launch())
        self.trainers.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.trainers.customContextMenuRequested.connect(self.profile_context_menu)
        tools = QHBoxLayout()
        layout.addLayout(tools)
        update_button = QPushButton(tr("Check update"))
        update_button.clicked.connect(self.check_update)
        tools.addWidget(update_button)
        visibility_button = QPushButton(tr("Check game visibility"))
        visibility_button.clicked.connect(self.check_game_visibility)
        tools.addWidget(visibility_button)
        self.launch_log_button = QPushButton(tr("View launch log"))
        self.launch_log_button.setEnabled(False)
        self.launch_log_button.clicked.connect(self.show_launch_log)
        tools.addWidget(self.launch_log_button)
        refresh_catalog = QPushButton(tr("Refresh FLiNG index"))
        refresh_catalog.clicked.connect(self.refresh_fling_index)
        tools.addWidget(refresh_catalog)
        layout.addWidget(QLabel(tr("Trainer source search")))
        search = QHBoxLayout()
        layout.addLayout(search)
        self.provider = QComboBox()
        self.provider.addItems(["All providers", "FLiNG", "XiaoXing"])
        search.addWidget(self.provider)
        self.query = QLineEdit()
        self.query.setPlaceholderText(tr("Game title"))
        self.query.returnPressed.connect(self.search)
        search.addWidget(self.query)
        self.search_button = QPushButton(tr("Search"))
        self.search_button.clicked.connect(self.search)
        search.addWidget(self.search_button)
        self.results = QListWidget()
        self.results.itemActivated.connect(lambda _: self.download_selected())
        self.results.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.results.customContextMenuRequested.connect(self.result_context_menu)
        layout.addWidget(self.results)
        self.search_status = QLabel("Search all providers or select one above.")
        self.search_status.setWordWrap(True)
        layout.addWidget(self.search_status)
        self.download_button = QPushButton(tr("Download"))
        self.download_button.clicked.connect(self.download_selected)
        layout.addWidget(self.download_button)
        imports = QHBoxLayout()
        layout.addLayout(imports)
        for label, action in (("Import archive", self.import_archive), ("Import direct link", self.import_link)):
            button = QPushButton(tr(label))
            button.clicked.connect(action)
            imports.addWidget(button)
        self.statusBar().showMessage("Double-click a result or select Download.")
        self.render()
        self.refresh()
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(self.auto_update)
        self.update_timer.start(24 * 60 * 60 * 1000)
        QTimer.singleShot(3000, self.auto_update)

    def change_target(self, target):
        is_steam = target == "Steam/Proton"
        self.steam_panel.setVisible(is_steam)
        self.bottle_panel.setVisible(not is_steam)
        self.choose_game_button.setVisible(not is_steam)
        if is_steam:
            self.game_label.setText("Steam game selected in the list above.")
            self.refresh_steam()
        else:
            self.clear_game()

    def refresh_steam(self):
        games = steam.discover_games()
        self.steam_games = {game.appid: game for game in games}
        self.steam_game.clear()
        for game in games:
            suffix = "" if game.proton_ready else " (no Proton prefix yet)"
            self.steam_game.addItem(f"{game.name}{suffix}", game.appid)
        self.statusBar().showMessage(f"Found {len(games)} Steam games.")

    def current_target(self):
        if self.target.currentText() == "Steam/Proton":
            appid = self.steam_game.currentData()
            return f"steam:{appid}" if appid else ""
        return self.bottle.currentText()

    def target_fields(self, target):
        if target.startswith("steam:"):
            appid = target.split(":", 1)[1]
            game = self.steam_games.get(appid)
            return {"backend": "steam", "bottle": "", "steam_appid": appid,
                    "game": game.name if game else ""}
        game = self.selected_game[1] if self.selected_game and self.selected_game[0] == target else ""
        return {"bottle": target, "game": game}

    def open_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            values = dialog.values()
            try:
                save_settings(settings_path(), values)
            except OSError as exc:
                QMessageBox.warning(self, "Settings", str(exc))
                return
            self.settings = values
            self.mode.setCurrentText(values["bottles_mode"])
            QMessageBox.information(self, "Settings", tr("Restart the manager to apply theme and language changes."))

    def refresh_fling_index(self):
        from cheater.providers.fling import FlingProvider
        self.statusBar().showMessage(tr("Refreshing FLiNG index…"))
        self.start_task(FlingProvider().refresh_index,
                        lambda entries: self.statusBar().showMessage(
                            f"FLiNG index refreshed: {len(entries)} entries."), quiet=True)

    def start_task(self, function, callback, quiet=False):
        if self.task_thread:
            self.statusBar().showMessage(tr("Another download or update is running."))
            return
        self.task_result = None
        self.task_error = None
        self.task_callback = callback
        self.task_quiet = quiet
        self.task_thread = TaskThread(function, self)
        self.task_thread.result.connect(self.task_received)
        self.task_thread.error.connect(self.task_failed)
        self.task_thread.finished.connect(self.task_finished)
        self.task_thread.start()

    def task_received(self, result):
        self.task_result = result

    def task_failed(self, error):
        self.task_error = error

    def task_finished(self):
        callback, result, error, quiet = self.task_callback, self.task_result, self.task_error, self.task_quiet
        self.task_thread.deleteLater()
        self.task_thread = None
        if error:
            self.statusBar().showMessage(error)
            if not quiet:
                QMessageBox.warning(self, tr("Request failed"), error)
        elif callback:
            callback(result)

    def auto_update(self):
        profiles = self.profiles.copy()
        if not self.task_thread and any(p.get("auto_update") and p.get("latest") for p in profiles):
            self.start_task(lambda: downloads.update_latest(profiles), self.apply_auto_updates, quiet=True)

    def apply_auto_updates(self, result):
        changes, errors = result
        profiles = self.profiles.copy()
        count = 0
        for index, old, updated in changes:
            if index < len(profiles) and profiles[index] == old:
                profiles[index] = updated
                count += 1
        if count:
            self.persist(profiles)
        if count or errors:
            self.statusBar().showMessage(f"Updated {count} profiles. " + "; ".join(errors))

    def result_context_menu(self, position):
        item = self.results.itemAt(position)
        if item is None:
            return
        self.results.setCurrentItem(item)
        self.show_source_menu(self.results, position, item.data(256))

    def profile_context_menu(self, position):
        item = self.trainers.itemAt(position)
        if item is None:
            return
        self.trainers.setCurrentItem(item)
        profile = self.profiles[self.trainers.row(item)]
        self.show_source_menu(self.trainers, position, profile.get("source_page") or profile.get("web_url"))

    def show_source_menu(self, widget, position, value):
        url = source_url(value)
        menu = QMenu(widget)
        visit = menu.addAction(tr("Visit source page"))
        copy = menu.addAction(tr("Copy source link"))
        visit.setEnabled(bool(url))
        copy.setEnabled(bool(url))
        selected = menu.exec(widget.mapToGlobal(position))
        if url and selected == visit:
            if not QDesktopServices.openUrl(QUrl(url)):
                self.statusBar().showMessage("Could not open the source page.")
        elif url and selected == copy:
            QApplication.clipboard().setText(url)
        menu.deleteLater()

    def download_selected(self):
        item = self.results.currentItem()
        bottle = self.current_target()
        if not item:
            QMessageBox.information(self, "Download", tr("Select a trainer search result first."))
            return
        if not bottle:
            QMessageBox.warning(self, tr("Bottle required"), tr("Select a Bottles or Steam game first."))
            return
        page, provider, title = item.data(256), item.data(257), item.data(258)
        if provider == "FLiNG":
            self.statusBar().showMessage(tr("Loading FLiNG releases…"))
            self.start_task(lambda: downloads.versions(page),
                            lambda releases: self.select_release(page, title, bottle, releases))
            return
        from .sources import discover
        self.statusBar().showMessage("Looking for standalone trainer downloads…")
        self.start_task(lambda: discover(page, provider),
                        lambda candidates: self.select_source_download(candidates, title, bottle))

    def select_source_download(self, candidates, title, bottle):
        if not candidates:
            QMessageBox.information(
                self, "No standalone download",
                "This result has no accessible standalone ZIP or EXE link. "
                "WeMod and Cheat Engine are excluded. Try another result or provider."
            )
            return
        candidate = candidates[0]
        if len(candidates) > 1:
            labels = [f"{i + 1}. {entry.label}" for i, entry in enumerate(candidates)]
            choice, ok = QInputDialog.getItem(self, "Select download", "Trainer file", labels, editable=False)
            if not ok:
                return
            candidate = candidates[labels.index(choice)]
        self.statusBar().showMessage(tr("Downloading trainer…"))
        self.start_task(lambda: downloads.download_public(candidate.url),
                        lambda files: self.add_source_downloaded(files, title, bottle, page))

    def add_source_downloaded(self, files, title, bottle, page):
        executable = self.choose_executable(files)
        if not executable:
            return
        profile = {"name": title, "executable": str(executable), **self.target_fields(bottle), "web_url": page}
        if self.persist(self.profiles + [profile]):
            self.statusBar().showMessage(tr("Downloaded and saved trainer profile."))

    def import_archive(self):
        bottle = self.current_target()
        if not bottle:
            QMessageBox.information(self, tr("Bottle required"), tr("Select a Bottles or Steam game first."))
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Select trainer archive"), str(Path.home()),
                                             "Trainer files (*.zip *.exe);;All files (*)")
        if not path:
            return
        password, ok = QInputDialog.getText(self, tr("Archive password"), tr("Optional ZIP password"),
                                            QLineEdit.EchoMode.Password)
        if ok:
            self.start_task(lambda: downloads.import_archive(path, password=password.encode() if password else None),
                            lambda files: self.add_external(files, Path(path).stem, bottle))

    def import_link(self):
        bottle = self.current_target()
        if not bottle:
            QMessageBox.information(self, tr("Bottle required"), tr("Select a Bottles or Steam game first."))
            return
        url, ok = QInputDialog.getText(self, tr("Import direct link"), tr("Public HTTPS ZIP or EXE link"))
        if not ok or not url.strip():
            return
        password, ok = QInputDialog.getText(self, tr("Archive password"), tr("Optional ZIP password"),
                                            QLineEdit.EchoMode.Password)
        if ok:
            self.start_task(lambda: downloads.download_public(url.strip(), password=password.encode() if password else None),
                            lambda files: self.add_external(files, "Imported trainer", bottle))

    def add_external(self, files, name, bottle):
        executable = self.choose_executable(files)
        if not executable:
            return
        title, ok = QInputDialog.getText(self, tr("Trainer name"), tr("Name"), text=name)
        if ok and title.strip():
            self.persist(self.profiles + [{"name": title.strip(), "executable": str(executable),
                                          **self.target_fields(bottle)}])

    def select_release(self, page, title, bottle, releases):
        if not releases:
            QMessageBox.information(self, "Download", tr("No supported FLiNG download links found."))
            return
        labels = [f"{i + 1}. {label}" for i, (label, _) in enumerate(releases)]
        choice, ok = QInputDialog.getItem(self, tr("Select release"), tr("Trainer version"), labels, editable=False)
        if not ok:
            return
        index = labels.index(choice)
        url = releases[index][1]
        password, ok = QInputDialog.getText(self, tr("Archive password"), tr("Optional ZIP password"), QLineEdit.EchoMode.Password)
        if not ok:
            return
        self.statusBar().showMessage(tr("Downloading trainer…"))
        self.start_task(lambda: downloads.download(url, password=password.encode() if password else None, source_page=page),
                        lambda files: self.add_downloaded(files, page, url, title, bottle, index == 0))

    def choose_executable(self, files):
        if len(files) == 1:
            return files[0]
        choices = [str(p) for p in files]
        choice, ok = QInputDialog.getItem(self, tr("Select executable"), tr("Trainer file"), choices, editable=False)
        return Path(choice) if ok else None

    def add_downloaded(self, files, page, url, title, bottle, latest):
        executable = self.choose_executable(files)
        if not executable:
            return
        profile = {"name": title, "executable": str(executable), **self.target_fields(bottle),
                   "source_page": page, "source_url": url, "latest": latest, "auto_update": False}
        if self.persist(self.profiles + [profile]):
            self.statusBar().showMessage(tr("Downloaded and saved trainer profile."))

    def check_update(self):
        row = self.trainers.currentRow()
        if row < 0:
            return
        profile = self.profiles[row].copy()
        if not profile.get("source_page"):
            QMessageBox.information(self, "Check update", tr("This profile has no FLiNG source page."))
            return
        self.start_task(lambda: downloads.versions(profile["source_page"]),
                        lambda releases: self.select_update(profile, releases))

    def select_update(self, profile, releases):
        if not releases:
            QMessageBox.information(self, "Check update", tr("No releases found."))
            return
        labels = [f"{i + 1}. {label}" for i, (label, _) in enumerate(releases)]
        choice, ok = QInputDialog.getItem(self, tr("Select release"), tr("Trainer version"), labels, editable=False)
        if not ok:
            return
        index = labels.index(choice)
        url = releases[index][1]
        if url == profile.get("source_url"):
            self.statusBar().showMessage(tr("This release is already installed."))
            return
        password, ok = QInputDialog.getText(self, tr("Archive password"), tr("Optional ZIP password"), QLineEdit.EchoMode.Password)
        if not ok:
            return
        self.start_task(lambda: downloads.download(url, password=password.encode() if password else None, source_page=profile["source_page"]),
                        lambda files: self.replace_downloaded(profile, files, url, index == 0))

    def replace_downloaded(self, profile, files, url, latest):
        executable = self.choose_executable(files)
        if not executable or profile not in self.profiles:
            return
        profiles = self.profiles.copy()
        profiles[profiles.index(profile)] = dict(profile, executable=str(executable), source_url=url,
                                                  latest=latest, auto_update=profile.get("auto_update", False) and latest)
        if self.persist(profiles):
            self.statusBar().showMessage(tr("Profile updated. Previous files remain in the library."))

    def refresh(self):
        self.bottles = None
        self.clear_game()
        self.bottle.clear()
        try:
            backend = Bottles(self.mode.currentText())
            names = backend.bottles()
            self.bottles = backend
            self.bottle.addItems(names)
            self.statusBar().showMessage(tr("Found {count} bottles.").format(count=len(names)))
        except BottlesError as exc:
            self.statusBar().showMessage(str(exc))

    def clear_game(self, *_):
        self.selected_game = None
        self.game_label.setText("Game: none selected")

    def choose_game(self):
        bottle = self.bottle.currentText()
        if not self.bottles or not bottle or self.programs_thread:
            self.statusBar().showMessage(tr("Select a bottle first."))
            return
        self.choose_game_button.setEnabled(False)
        self.programs_thread = ProgramsThread(self.bottles, bottle, self)
        self.programs_thread.results.connect(lambda programs: self.select_game(bottle, programs))
        self.programs_thread.error.connect(lambda message: self.statusBar().showMessage(message))
        self.programs_thread.finished.connect(self.programs_finished)
        self.programs_thread.start()
        self.statusBar().showMessage(tr("Loading Bottles programs…"))

    def select_game(self, bottle, programs):
        if bottle != self.bottle.currentText():
            return
        if not programs:
            self.statusBar().showMessage(tr("No saved programs in this bottle. Add the game in Bottles first."))
            return
        game, ok = QInputDialog.getItem(self, tr("Select game"), tr("Bottles program"), programs, editable=False)
        if ok and game:
            self.selected_game = (bottle, game)
            self.game_label.setText(tr("Game: ") + game)
            self.statusBar().showMessage(tr("Game selected. New trainer profiles will remember it."))

    def programs_finished(self):
        self.programs_thread.deleteLater()
        self.programs_thread = None
        self.choose_game_button.setEnabled(True)

    def render(self):
        self.trainers.clear()
        for profile in self.profiles:
            target = (profile.get("game") or profile.get("steam_appid", "Steam")) if profile.get("backend") == "steam" else (profile["bottle"] or "Linux")
            self.trainers.addItem(f"{profile['name']} — {target} ({profile.get('backend', 'bottles')})")

    def persist(self, profiles):
        if self.path is None:
            QMessageBox.warning(self, tr("Profile error"), "Resolve the existing profile file before saving.")
            return False
        try:
            save_profiles(self.path, profiles)
        except OSError as exc:
            QMessageBox.warning(self, tr("Save failed"), str(exc))
            return False
        self.profiles = profiles
        self.render()
        return True

    def add(self):
        bottle = self.current_target()
        if not bottle:
            QMessageBox.warning(self, tr("Launch target required"), "Select a Bottles or Steam game first.")
            return
        filename, _ = QFileDialog.getOpenFileName(self, tr("Select Windows trainer"), str(Path.home()), "Executables (*.exe);;All files (*)")
        if not filename:
            return
        name, ok = QInputDialog.getText(self, tr("Trainer name"), "Name", text=Path(filename).stem)
        if ok and name.strip():
            self.persist(self.profiles + [{"name": name.strip(), "executable": filename, **self.target_fields(bottle)}])

    def add_native(self):
        filename, _ = QFileDialog.getOpenFileName(self, tr("Select Linux trainer"), str(Path.home()))
        if not filename:
            return
        name, ok = QInputDialog.getText(self, tr("Trainer name"), "Name", text=Path(filename).name)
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
            profiles[row] = dict(self.profiles[row], **dialog.profile())
            if any(profiles[row].get(key) != self.profiles[row].get(key) for key in ("executable", "backend")):
                for key in ("source_page", "source_url", "web_url", "latest", "auto_update"):
                    profiles[row].pop(key, None)
            self.persist(profiles)

    def launch_game(self):
        row = self.trainers.currentRow()
        if row < 0:
            return
        profile = self.profiles[row]
        if profile.get("backend") == "steam":
            try:
                steam.launch_game(profile.get("steam_appid", ""))
                self.statusBar().showMessage("Steam game launch requested.")
            except steam.SteamError as exc:
                QMessageBox.warning(self, tr("Launch failed"), str(exc))
            return
        if not profile.get("game"):
            QMessageBox.information(self, tr("Game required"), tr("Edit the profile and enter its Bottles program name."))
            return
        try:
            backend = self.bottles or Bottles(self.mode.currentText())
            backend.launch_program(profile["bottle"], profile["game"])
            self.statusBar().showMessage(tr("Game launch requested through Bottles."))
        except BottlesError as exc:
            QMessageBox.warning(self, tr("Launch failed"), str(exc))

    def launch(self):
        row = self.trainers.currentRow()
        if row < 0:
            return
        profile = self.profiles[row]
        if profile.get("backend", "bottles") == "bottles" and not Path(profile["executable"]).is_file():
            QMessageBox.warning(self, tr("Missing trainer"), profile["executable"])
            return
        try:
            if profile.get("backend") == "steam":
                launch = steam.launch_trainer(profile.get("steam_appid", ""), profile["executable"])
                self.last_launch_log = launch.log_path
                self.launch_log_button.setEnabled(True)
                self.steam_launches.append(launch)
                self.launch_monitor.start()
                self.statusBar().showMessage("Starting Protontricks. Use View launch log for diagnostics.")
                return
            if profile.get("backend", "bottles") == "native":
                launch_native(profile["executable"])
                self.statusBar().showMessage(tr("Native trainer launch requested."))
                return
            backend = self.bottles or Bottles(self.mode.currentText())
            backend.launch(profile["bottle"], profile["executable"])
            self.statusBar().showMessage(tr("Launch requested through Bottles; check Bottles for errors."))
        except (BottlesError, steam.SteamError, ValueError) as exc:
            QMessageBox.warning(self, tr("Launch failed"), str(exc))

    def check_game_visibility(self):
        row = self.trainers.currentRow()
        if row < 0 or self.profiles[row].get("backend") != "steam":
            QMessageBox.information(self, "Game visibility", "Select a Steam trainer profile first.")
            return
        appid = self.profiles[row]["steam_appid"]
        expected, ok = QInputDialog.getText(
            self, "Game visibility", "Windows process name to check (optional, for example GTA5_Enhanced.exe)"
        )
        if not ok:
            return
        self.statusBar().showMessage("Checking processes in the Proton prefix…")
        self.start_task(lambda: steam.visible_processes(appid),
                        lambda processes: self.show_visible_processes(processes, expected.strip()))

    def show_visible_processes(self, processes, expected):
        if expected:
            found = expected.casefold() in {name.casefold() for name in processes}
            summary = f"{expected}: {'visible' if found else 'not visible'} in this Proton environment."
        else:
            summary = "Windows processes visible in this Proton environment."
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Game visibility")
        dialog.setText(summary)
        dialog.setInformativeText("Process visibility alone does not verify trainer compatibility.")
        dialog.setDetailedText("\n".join(processes))
        dialog.exec()

    def show_launch_log(self):
        if not self.last_launch_log:
            return
        try:
            text = self.last_launch_log.read_text(encoding="utf-8", errors="replace")[-16000:]
        except OSError as exc:
            text = str(exc)
        dialog = QMessageBox(self)
        dialog.setWindowTitle(tr("View launch log"))
        dialog.setText(str(self.last_launch_log))
        dialog.setDetailedText(text or "No output yet.")
        dialog.exec()

    def check_steam_launches(self):
        running = []
        for launch in self.steam_launches:
            code = launch.process.poll()
            if code is None:
                running.append(launch)
            elif code != 0:
                self.last_launch_log = launch.log_path
                self.statusBar().showMessage(f"Protontricks exited with code {code}. See launch log.")
                dialog = QMessageBox(self)
                dialog.setIcon(QMessageBox.Icon.Warning)
                dialog.setWindowTitle(tr("Launch failed"))
                dialog.setText(f"Protontricks exited with code {code}.")
                dialog.setInformativeText(str(launch.log_path))
                try:
                    dialog.setDetailedText(launch.log_path.read_text(encoding="utf-8", errors="replace")[-16000:])
                except OSError:
                    pass
                dialog.exec()
            else:
                self.statusBar().showMessage("Protontricks exited. Check the launch log if no trainer appeared.")
        self.steam_launches = running
        if not running:
            self.launch_monitor.stop()

    def remove(self):
        row = self.trainers.currentRow()
        if row >= 0:
            self.persist(self.profiles[:row] + self.profiles[row + 1:])

    def search(self):
        query = self.query.text().strip()
        if not query or self.search_thread:
            return
        self.results.clear()
        self.search_batches = {}
        self.search_status.setText("Searching…")
        self.search_button.setEnabled(False)
        self.search_thread = QThread(self)
        self.worker = SearchWorker(query, self.provider.currentText())
        self.worker.moveToThread(self.search_thread)
        self.search_thread.started.connect(self.worker.run)
        self.worker.results.connect(self.show_results)
        self.worker.error.connect(lambda message: self.search_status.setText("Search failed: " + message))
        self.worker.finished.connect(self.search_thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.search_thread.finished.connect(self.search_finished)
        self.search_thread.start()
        self.statusBar().showMessage(f"Searching {self.provider.currentText()}…")

    def show_results(self, batch):
        self.search_batches[batch.provider] = batch
        for result in batch.results:
            item = QListWidgetItem(f"{result.title} — {result.provider}")
            item.setData(256, result.url)
            item.setData(257, result.provider)
            item.setData(258, result.title)
            self.results.addItem(item)
        summaries = []
        errors = []
        for provider in ("FLiNG", "XiaoXing"):
            if provider not in self.search_batches:
                continue
            current = self.search_batches[provider]
            summaries.append(f"{provider}: failed" if current.error else f"{provider}: {len(current.results)}")
            if current.error:
                errors.append(f"{provider}: {current.error}")
        self.search_status.setText(" | ".join(summaries))
        if not any(batch.results for batch in self.search_batches.values()):
            self.search_status.setText(" | ".join(summaries) + " — no matches so far")
        self.search_status.setToolTip("\n".join(errors))
        self.statusBar().showMessage(f"{self.results.count()} results. Double-click to download.")

    def search_finished(self):
        self.search_thread.deleteLater()
        self.search_thread = None
        self.worker = None
        self.search_button.setEnabled(True)

    def closeEvent(self, event):
        if self.task_thread or (self.search_thread and self.search_thread.isRunning()) or (self.programs_thread and self.programs_thread.isRunning()):
            self.statusBar().showMessage(tr("Wait for the current Bottles or search request to finish before closing."))
            event.ignore()
            return
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    try:
        settings = load_settings(settings_path())
    except (ValueError, OSError) as exc:
        QMessageBox.warning(None, "Settings", f"Could not read settings: {exc}")
        settings = load_settings(Path("/nonexistent-linux-cheat-manager-settings"))
    set_language(settings["language"])
    apply_theme(app, settings["theme"])
    window = ManagerWindow(settings)
    window.show()
    return app.exec()
