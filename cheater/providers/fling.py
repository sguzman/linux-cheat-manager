"""Search the official FLiNG trainer index for source pages."""
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import requests

from .mrantifun import Trainer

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
        # Search works offline even when the source rejects automated requests.
        for path in (self.cache, CATALOG):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, list) and data and all(
                    isinstance(x, dict) and isinstance(x.get("title"), str)
                    and isinstance(x.get("url"), str) for x in data
                ):
                    return data
            except (OSError, ValueError):
                continue
        raise ValueError("The bundled FLiNG catalog is unavailable.")

    def refresh_index(self):
        response = requests.get(INDEX_URL, timeout=20)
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

    def search(self, query):
        words = re.findall(r"\w+", query.casefold())
        if not words:
            return []
        return [Trainer(x["title"], x["url"], "FLiNG") for x in self.index()
                if all(word in x["title"].casefold() for word in words)]
