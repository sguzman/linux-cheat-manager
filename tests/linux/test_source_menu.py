import os
from unittest.mock import patch, MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QApplication

from linux_cheat_manager.gui import ManagerWindow, source_url
from linux_cheat_manager.settings import DEFAULTS


def test_source_url_validation():
    url = "https://flingtrainer.com/trainer/game/"
    assert source_url(url) == url
    assert source_url("https://www.xiaoxingjie.com/archives/1")
    for invalid in (None, "file:///tmp/file", "https://flingtrainer.com.evil.example/",
                    "https://user@flingtrainer.com/", "https://flingtrainer.com:123/"):
        assert source_url(invalid) is None


def test_visit_action_opens_source():
    app = QApplication.instance() or QApplication([])
    url = "https://flingtrainer.com/trainer/game/"
    with patch.object(ManagerWindow, "refresh"), \
         patch("linux_cheat_manager.gui.load_profiles", return_value=[]):
        window = ManagerWindow(DEFAULTS.copy())
    menu = MagicMock()
    visit, copy = MagicMock(), MagicMock()
    menu.addAction.side_effect = [visit, copy]
    menu.exec.return_value = visit
    with patch("linux_cheat_manager.gui.QMenu", return_value=menu), \
         patch("linux_cheat_manager.gui.QDesktopServices.openUrl", return_value=True) as open_url:
        window.show_source_menu(window.results, QPoint(), url)
    assert open_url.call_args.args[0].toString() == url
    menu.deleteLater.assert_called_once()
    window.close()
    app.processEvents()
