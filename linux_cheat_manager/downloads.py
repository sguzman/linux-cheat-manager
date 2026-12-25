"""Download explicitly selected FLiNG archives into a private trainer library."""
import hashlib
import ipaddress
import os
from pathlib import Path, PurePosixPath
import stat
import socket
import tempfile
from urllib.parse import urljoin, urlparse
import zipfile

from bs4 import BeautifulSoup
import requests

from cheater.http import HTTP_HEADERS

MAX_BYTES = 200 * 1024 * 1024
HOSTS = ("flingtrainer.com", "www.flingtrainer.com")


def trusted_url(url):
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in HOSTS and not parsed.username and not parsed.password


def fetch(url, referer=None, **kwargs):
    headers = dict(HTTP_HEADERS)
    if referer:
        if not trusted_url(referer):
            raise ValueError("Invalid FLiNG source page.")
        headers["Referer"] = referer
    for _ in range(6):
        if not trusted_url(url):
            raise ValueError("Download redirected outside the official FLiNG site.")
        response = requests.get(url, headers=headers, timeout=(15, 30), allow_redirects=False, **kwargs)
        if response.is_redirect:
            location = response.headers.get("Location")
            response.close()
            if not location:
                raise ValueError("Missing redirect destination.")
            url = urljoin(url, location)
            continue
        if response.status_code == 403:
            response.close()
            raise ValueError("FLiNG denied access to this page or download (HTTP 403).")
        response.raise_for_status()
        return response
    raise ValueError("Too many redirects.")


def versions(page):
    if not trusted_url(page) or not urlparse(page).path.startswith("/trainer/"):
        raise ValueError("Select an official FLiNG trainer page.")
    with fetch(page) as response:
        soup = BeautifulSoup(response.text, "html.parser")
    found = {}
    for link in soup.select("a[href]"):
        url = urljoin(page, link["href"])
        if trusted_url(url) and urlparse(url).path.startswith("/downloads/"):
            label = link.get_text(" ", strip=True) or url
            found.setdefault(url, label)
    return [(label, url) for url, label in found.items()]


def data_root():
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "linux-cheat-manager/trainers"


def unpack_zip(archive, target, password=None):
    total = 0
    with zipfile.ZipFile(archive) as source:
        for item in source.infolist():
            name = item.filename.replace("\\", "/")
            relative = PurePosixPath(name)
            total += item.file_size
            mode = item.external_attr >> 16
            if (relative.is_absolute() or ".." in relative.parts or not relative.parts
                    or ":" in name or stat.S_ISLNK(mode) or total > MAX_BYTES):
                raise ValueError("Unsafe or oversized trainer archive.")
            destination = target.joinpath(*relative.parts)
            if item.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with source.open(item, pwd=password) as reader, destination.open("xb") as writer:
                    while chunk := reader.read(1024 * 1024):
                        writer.write(chunk)


def is_executable(path):
    with path.open("rb") as stream:
        return stream.read(2) == b"MZ"


def store_chunks(chunks, root=None, password=None):
    """Store an archive or executable atomically without running it."""
    root = Path(root) if root else data_root()
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as work:
        work = Path(work)
        archive = work / "download"
        digest = hashlib.sha256()
        count = 0
        with archive.open("wb") as output:
            for chunk in chunks:
                count += len(chunk)
                if count > MAX_BYTES:
                    raise ValueError("Trainer download exceeds the size limit.")
                digest.update(chunk)
                output.write(chunk)
        if count == 0:
            raise ValueError("Empty trainer download.")
        unpacked = work / "files"
        unpacked.mkdir()
        if zipfile.is_zipfile(archive):
            unpack_zip(archive, unpacked, password)
        elif is_executable(archive):
            archive.rename(unpacked / "trainer.exe")
        else:
            raise ValueError("The file is not a supported ZIP or executable.")
        executables = sorted(p for p in unpacked.rglob("*") if p.is_file() and p.suffix.lower() == ".exe")
        from .sources import excluded
        executables = [p for p in executables if not excluded(p.name)]
        if not executables:
            raise ValueError("No supported standalone trainer executable found.")
        final = root / digest.hexdigest()
        relative = [p.relative_to(unpacked) for p in executables]
        if not final.exists():
            unpacked.rename(final)
        return [final / path for path in relative]


def download(url, root=None, password=None, source_page=None):
    if not trusted_url(url) or not urlparse(url).path.startswith("/downloads/"):
        raise ValueError("Select an official FLiNG download link.")
    with fetch(url, referer=source_page, stream=True) as response:
        return store_chunks(response.iter_content(1024 * 1024), root, password)


def import_archive(path, root=None, password=None):
    with Path(path).open("rb") as stream:
        return store_chunks(iter(lambda: stream.read(1024 * 1024), b""), root, password)


def validate_public_url(url):
    from .sources import excluded
    parsed = urlparse(url)
    if excluded(url):
        raise ValueError("WeMod and Cheat Engine downloads are excluded.")
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError("Use a public HTTPS download link without credentials.")
    addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise ValueError("Download links must point to a public address.")


def download_public(url, root=None, password=None):
    for _ in range(6):
        validate_public_url(url)
        with requests.get(url, timeout=(15, 30), stream=True, allow_redirects=False) as response:
            if response.is_redirect:
                location = response.headers.get("Location")
                if not location:
                    raise ValueError("Missing redirect destination.")
                url = urljoin(url, location)
                continue
            response.raise_for_status()
            return store_chunks(response.iter_content(1024 * 1024), root, password)
    raise ValueError("Too many redirects.")


def update_latest(profiles):
    """Prepare updates only for profiles explicitly opted into the latest FLiNG release."""
    changes, errors = [], []
    for index, profile in enumerate(profiles):
        if not profile.get("auto_update") or not profile.get("latest") or not profile.get("source_page"):
            continue
        try:
            releases = versions(profile["source_page"])
            if not releases:
                raise ValueError("No FLiNG releases found.")
            url = releases[0][1]
            if url == profile.get("source_url"):
                continue
            files = download(url, source_page=profile["source_page"])
            matching = [p for p in files if p.name == Path(profile["executable"]).name]
            if len(matching) == 1:
                executable = matching[0]
            elif len(files) == 1:
                executable = files[0]
            else:
                raise ValueError("Multiple executables found; select a release manually.")
            updated = dict(profile, executable=str(executable), source_url=url)
            changes.append((index, profile, updated))
        except Exception as exc:
            errors.append(f"{profile['name']}: {exc}")
    return changes, errors
