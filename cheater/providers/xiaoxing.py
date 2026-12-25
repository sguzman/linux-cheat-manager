"""Search XiaoXing's public WordPress index for trainer source pages."""
import html
from urllib.parse import urlparse

import requests

from .base import Trainer
from ..http import HTTP_HEADERS

SEARCH_URL = "https://www.xiaoxingjie.com/wp-json/wp/v2/search"


class XiaoXingProvider:
    def search(self, query):
        response = requests.get(SEARCH_URL, params={"search": query, "per_page": 50, "type": "post"}, headers=HTTP_HEADERS, timeout=20)
        response.raise_for_status()
        results = response.json()
        if not isinstance(results, list):
            raise ValueError("Unexpected XiaoXing search response")
        trainers = []
        for item in results:
            if not isinstance(item, dict):
                continue
            url = item.get("url", "")
            title = item.get("title", "")
            parsed = urlparse(url)
            if (parsed.scheme == "https" and parsed.hostname in ("www.xiaoxingjie.com", "xiaoxingjie.com")
                    and isinstance(title, str) and title):
                trainers.append(Trainer(html.unescape(title), url, "XiaoXing"))
        return trainers
