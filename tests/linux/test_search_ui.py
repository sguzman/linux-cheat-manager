"""Exercise the real Qt search worker without Bottles or network access."""
import os
import time
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from cheater.providers import Trainer
from linux_cheat_manager.gui import ManagerWindow
from linux_cheat_manager.settings import DEFAULTS


def test_combined_search_displays_both_providers():
    app = QApplication.instance() or QApplication([])
    with patch.object(ManagerWindow, "refresh"), \
         patch("linux_cheat_manager.gui.load_profiles", return_value=[]), \
         patch("cheater.providers.xiaoxing.XiaoXingProvider.search",
               return_value=[Trainer("Elden Ring", "https://www.xiaoxingjie.com/archives/1", "XiaoXing")]):
        window = ManagerWindow(DEFAULTS.copy())
        assert window.provider.currentText() == "All providers"
        window.query.setText("Elden Ring")
        window.search()
        deadline = time.monotonic() + 5
        while window.search_thread is not None and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)
        assert window.search_thread is None
        assert window.results.count() >= 2
        assert "FLiNG:" in window.search_status.text()
        assert "XiaoXing: 1" in window.search_status.text()
        window.close()
        app.processEvents()
