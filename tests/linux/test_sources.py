from unittest.mock import MagicMock, patch

import pytest

from linux_cheat_manager import sources, downloads


def test_mrantifun_attachment_and_exclusions():
    html = """
    <article class="message"><div class="message-body">
    <div class="file"><a class="file-preview" href="/attachments/game-trainer.42/"></a>
    <span class="file-name" title="Game Trainer.zip">Game Trainer.zip</span></div>
    <div class="file"><a class="file-preview" href="/attachments/wemod-game.43/"></a>
    <span class="file-name" title="WeMod Game Setup.exe">WeMod Game Setup.exe</span></div>
    <a href="https://example.org/Cheat-Engine.zip">Cheat Engine.zip</a>
    <a href="https://example.org/page">Download page</a>
    </div></article>"""
    result = sources.file_candidates(html, "https://mrantifun.net/threads/game.1/", "MrAntiFun")
    assert result == [sources.Candidate("Game Trainer.zip", "https://mrantifun.net/attachments/game-trainer.42/")]


def test_belmont_we_mod_only_is_not_downloadable():
    html = """
    <article class="message"><div class="message-body">
    <div class="file"><a class="file-preview" href="/attachments/wemod-castlevania-steam-setup-exe.16961/"></a>
    <span class="file-name" title="WeMod Castlevania Steam Setup.exe"></span></div>
    <a href="https://www.wemod.com/download?game_id=126055">Download it now from WeMod</a>
    </div></article>"""
    assert not sources.file_candidates(html, "https://mrantifun.net/threads/game.1/", "MrAntiFun")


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
            sources.discover("https://mrantifun.net/threads/game.1/", "MrAntiFun")
        assert get.call_count == 1


def test_excluded_downloads_are_rejected():
    with pytest.raises(ValueError, match="excluded"):
        downloads.validate_public_url("https://www.wemod.com/download")
