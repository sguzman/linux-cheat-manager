"""Search the official FLiNG trainer index for source pages."""
import json
import os
from pathlib import Path
import re
import tempfile
import unicodedata
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import requests

from .base import Trainer
from ..http import HTTP_HEADERS

INDEX_URL = "https://flingtrainer.com/all-trainers/"
CATALOG = Path(__file__).with_name("fling_catalog.json")


class FlingProvider:
    def __init__(self, cache_dir=None):
        self.cache = (Path(cache_dir) if cache_dir else
                      Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "linux-cheat-manager") / "fling-index.json"

    @staticmethod
    def parse_index(html):
        soup = BeautifulSoup(html, "html.parser")
        entries = {}
        for link in soup.select(".letter-section a[href]"):
            url = urljoin(INDEX_URL, link["href"])
            parsed = urlparse(url)
            title = " ".join(link.get_text(" ", strip=True).split())
            if (parsed.scheme != "https" or parsed.hostname not in ("flingtrainer.com", "www.flingtrainer.com")
                    or not parsed.path.startswith("/trainer/") or not title):
                continue
            entries[url] = {"title": title, "url": url}
        return list(entries.values())

    def index(self):
        # A stale or partial cache must never hide the bundled catalog.
        entries = {}
        for path in (CATALOG, self.cache):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(data, list):
                    continue
                for item in data:
                    if isinstance(item, dict) and isinstance(item.get("title"), str) and isinstance(item.get("url"), str):
                        parsed = urlparse(item["url"])
                        if (parsed.scheme == "https" and parsed.hostname in ("flingtrainer.com", "www.flingtrainer.com")
                                and parsed.path.startswith("/trainer/")):
                            entries[item["url"]] = item
            except (OSError, ValueError):
                continue
        if not entries:
            raise ValueError("The FLiNG catalog is unavailable.")
        return list(entries.values())

    def refresh_index(self):
        response = requests.get(INDEX_URL, headers=HTTP_HEADERS, timeout=20)
        if response.status_code == 403:
            raise ValueError("FLiNG denied the catalog refresh. The bundled catalog remains available.")
        response.raise_for_status()
        entries = self.parse_index(response.text)
        if not entries:
            raise ValueError("FLiNG index format was not recognized.")
        try:
            self.cache.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.cache.parent, delete=False) as stream:
                temporary = Path(stream.name)
                try:
                    json.dump(entries, stream)
                except BaseException:
                    temporary.unlink(missing_ok=True)
                    raise
            try:
                temporary.replace(self.cache)
            finally:
                temporary.unlink(missing_ok=True)
        except OSError:
            pass  # Searching still works if the cache directory is read-only.
        return entries

    @staticmethod
    def search_words(value):
        value = unicodedata.normalize("NFKD", value.casefold())
        value = "".join(c for c in value if not unicodedata.combining(c))
        value = re.sub(r"['’‘]", "", value)
        return re.findall(r"[^\W_]+", value)

    def search(self, query):
        words = self.search_words(query)
        if not words:
            return []
        results = []
        for item in self.index():
            title = " ".join(self.search_words(item["title"]))
            if all(word in title for word in words):
                results.append(Trainer(item["title"], item["url"], "FLiNG"))
        return results
