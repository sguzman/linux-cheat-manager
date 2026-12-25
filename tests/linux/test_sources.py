from unittest.mock import MagicMock, patch

import pytest

from linux_cheat_manager import sources, downloads


def test_xiaoxing_direct_files_only():
    html = '<div class="entry-content"><a href="https://example.org/game.zip">Trainer</a><a href="/share">Share</a></div>'
    assert sources.file_candidates(html, "https://www.xiaoxingjie.com/archives/1", "XiaoXing") == [
        sources.Candidate("Trainer", "https://example.org/game.zip")
    ]


def test_discovery_checks_source_and_does_not_follow_external_redirect():
    response = MagicMock()
    response.__enter__.return_value = response
    response.is_redirect = True
    response.headers = {"Location": "https://example.org/page"}
    with patch.object(sources, "validate_public_url"), patch.object(sources.requests, "get", return_value=response) as get:
        with pytest.raises(ValueError, match="Invalid trainer source"):
            sources.discover("https://www.xiaoxingjie.com/archives/1", "XiaoXing")
        assert get.call_count == 1


def test_excluded_downloads_are_rejected():
    with pytest.raises(ValueError, match="excluded"):
        downloads.validate_public_url("https://www.wemod.com/download")
