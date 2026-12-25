import io
from pathlib import Path
from unittest.mock import MagicMock, patch
import zipfile

import pytest

from linux_cheat_manager import downloads


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)


def test_rejects_traversal(tmp_path):
    archive = tmp_path / "archive.zip"
    make_zip(archive, {"../escape.exe": b"MZ"})
    target = tmp_path / "target"
    target.mkdir()
    with pytest.raises(ValueError):
        downloads.unpack_zip(archive, target)
    assert not (tmp_path / "escape.exe").exists()


def test_download_preserves_files_and_reuses_content(tmp_path):
    archive = tmp_path / "fixture.zip"
    make_zip(archive, {"trainer/a.exe": b"MZ test", "trainer/data.txt": b"data"})
    data = archive.read_bytes()
    def response():
        mock = MagicMock()
        mock.__enter__.return_value = mock
        mock.iter_content.return_value = [data]
        return mock
    with patch.object(downloads, "fetch", side_effect=lambda *a, **k: response()):
        first = downloads.download("https://flingtrainer.com/downloads/test", tmp_path / "library")
        second = downloads.download("https://flingtrainer.com/downloads/test", tmp_path / "library")
    assert first == second
    assert first[0].read_bytes() == b"MZ test"
    assert (first[0].parent / "data.txt").read_bytes() == b"data"


def test_rejects_external_url():
    assert not downloads.trusted_url("https://flingtrainer.com.evil.example/downloads/test")
    with pytest.raises(ValueError):
        downloads.fetch("https://example.org/file")


def test_update_only_opted_in_and_preserves_original(tmp_path):
    original = {"name": "Game", "executable": "/old/a.exe", "bottle": "Game",
                "source_page": "https://flingtrainer.com/trainer/game/",
                "source_url": "https://flingtrainer.com/downloads/old", "latest": True, "auto_update": True}
    other = dict(original, auto_update=False)
    with patch.object(downloads, "versions", return_value=[("new", "https://flingtrainer.com/downloads/new")]) as versions, \
         patch.object(downloads, "download", return_value=[tmp_path / "a.exe"]):
        changes, errors = downloads.update_latest([original, other])
    assert not errors and len(changes) == 1
    assert original["executable"] == "/old/a.exe"
    assert changes[0][2]["executable"] == str(tmp_path / "a.exe")
    assert versions.call_count == 1


def test_update_failure_preserves_profile():
    profile = {"name": "Game", "latest": True, "auto_update": True, "source_page": "bad"}
    with patch.object(downloads, "versions", side_effect=ValueError("offline")):
        changes, errors = downloads.update_latest([profile])
    assert not changes and "offline" in errors[0]


def test_rejects_symlink_archive(tmp_path):
    archive = tmp_path / "links.zip"
    with zipfile.ZipFile(archive, "w") as source:
        entry = zipfile.ZipInfo("link")
        entry.create_system = 3
        entry.external_attr = (0o120777 << 16)
        source.writestr(entry, "../outside")
    target = tmp_path / "target"
    target.mkdir()
    with pytest.raises(ValueError):
        downloads.unpack_zip(archive, target)


def test_versions_only_returns_official_download_links():
    response = MagicMock()
    response.__enter__.return_value = response
    response.text = '<a href="/downloads/abc">Release</a><a href="https://example.org/downloads/x">Bad</a>'
    with patch.object(downloads, "fetch", return_value=response):
        assert downloads.versions("https://flingtrainer.com/trainer/game/") == [
            ("Release", "https://flingtrainer.com/downloads/abc")
        ]


def test_import_local_archive(tmp_path):
    archive = tmp_path / "trainer.zip"
    make_zip(archive, {"game.exe": b"MZ test", "support.dat": b"data"})
    files = downloads.import_archive(archive, tmp_path / "library")
    assert files[0].read_bytes() == b"MZ test"
    assert (files[0].parent / "support.dat").read_bytes() == b"data"


def test_public_url_rejects_private_and_credentials():
    with pytest.raises(ValueError):
        downloads.validate_public_url("http://example.org/file")
    with pytest.raises(ValueError):
        downloads.validate_public_url("https://user:pass@example.org/file")
    with patch("socket.getaddrinfo", return_value=[(None, None, None, None, ("127.0.0.1", 443))]):
        with pytest.raises(ValueError):
            downloads.validate_public_url("https://example.org/file")


def test_public_download_checks_redirect_before_following(tmp_path):
    response = MagicMock()
    response.__enter__.return_value = response
    response.is_redirect = True
    response.headers = {"Location": "https://localhost/file"}
    def validate(url):
        if "localhost" in url:
            raise ValueError("private")
    with patch.object(downloads, "validate_public_url", side_effect=validate) as check, \
         patch("requests.get", return_value=response) as get:
        with pytest.raises(ValueError, match="private"):
            downloads.download_public("https://example.org/file", tmp_path)
    assert check.call_count == 2
    assert get.call_count == 1


def test_fling_download_sends_source_referer_on_redirect():
    first = MagicMock()
    first.is_redirect = True
    first.headers = {"Location": "https://flingtrainer.com/files/game.exe"}
    second = MagicMock()
    second.is_redirect = False
    second.status_code = 200
    page = "https://flingtrainer.com/trainer/game/"
    with patch.object(downloads.requests, "get", side_effect=[first, second]) as get:
        assert downloads.fetch("https://flingtrainer.com/downloads/abc", referer=page) is second
    assert get.call_count == 2
    for call in get.call_args_list:
        assert call.kwargs["headers"]["Referer"] == page
        assert "LinuxCheatManager/" in call.kwargs["headers"]["User-Agent"]


def test_fling_denial_is_reported():
    response = MagicMock()
    response.is_redirect = False
    response.status_code = 403
    with patch.object(downloads.requests, "get", return_value=response):
        with pytest.raises(ValueError, match="HTTP 403"):
            downloads.fetch("https://flingtrainer.com/downloads/abc")
    response.close.assert_called_once()
