"""Resolve public standalone trainer files from provider result pages."""
from dataclasses import dataclass
from pathlib import PurePosixPath
import re
from urllib.parse import unquote, urljoin, urlparse

from bs4 import BeautifulSoup
import requests

from .downloads import validate_public_url


@dataclass(frozen=True)
class Candidate:
    label: str
    url: str


HOSTS = {
    "MrAntiFun": ("mrantifun.net", "www.mrantifun.net"),
    "XiaoXing": ("xiaoxingjie.com", "www.xiaoxingjie.com"),
}
EXCLUDED = ("wemod", "cheatengine")


def excluded(value):
    compact = re.sub(r"[^a-z0-9]", "", unquote(value).casefold())
    return any(name in compact for name in EXCLUDED)


def file_candidates(html, page, provider):
    soup = BeautifulSoup(html, "html.parser")
    found = {}
    selectors = "article.message .message-body a[href], article.message .attachment a[href], article.message a.file-preview[href]" if provider == "MrAntiFun" else ".entry-content a[href], article a[href]"
    for link in soup.select(selectors):
        url = urljoin(page, link["href"])
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            continue
        label = link.get_text(" ", strip=True)
        parent = link.find_parent(class_="file")
        if parent:
            name = parent.select_one(".file-name")
            if name:
                label = name.get("title") or name.get_text(" ", strip=True)
        path = unquote(parsed.path)
        filename = PurePosixPath(path).name
        if excluded(url + " " + label):
            continue
        attachment = (provider == "MrAntiFun" and parsed.hostname in HOSTS[provider]
                      and path.startswith("/attachments/") and parent is not None)
        direct = re.search(r"\.(zip|exe)$", filename, re.I) or re.search(r"\.(zip|exe)$", label, re.I)
        if not attachment and not direct:
            continue
        found.setdefault(url, Candidate(label or filename or "Trainer archive", url))
    return list(found.values())


def discover(page, provider):
    if provider not in HOSTS:
        raise ValueError("Unsupported trainer source.")
    url = page
    for _ in range(6):
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname not in HOSTS[provider]:
            raise ValueError("Invalid trainer source page.")
        validate_public_url(url)
        with requests.get(url, timeout=(15, 30), allow_redirects=False) as response:
            if response.is_redirect:
                location = response.headers.get("Location")
                if not location:
                    raise ValueError("Missing redirect destination.")
                url = urljoin(url, location)
                continue
            response.raise_for_status()
            return file_candidates(response.text, url, provider)
    raise ValueError("Too many source redirects.")
