from unittest.mock import patch

import pytest
import requests

from cheater.providers.fling import FlingProvider

HTML = """
<div class="letter-section">
<a href="/trainer/example-trainer/">Example Trainer</a>
<a href="https://example.org/trainer/bad/">Bad</a>
<a href="/about/">About</a>
<a href="/trainer/example-trainer/">Example Trainer</a>
</div>
"""


def test_parse_index():
    assert FlingProvider.parse_index(HTML) == [
        {"title": "Example Trainer", "url": "https://flingtrainer.com/trainer/example-trainer/"}
    ]


def test_bundled_search_never_contacts_site(tmp_path):
    provider = FlingProvider(tmp_path)
    with patch("cheater.providers.fling.requests.get", side_effect=AssertionError("network")):
        assert provider.search("elden ring")
        assert provider.search("unlikely nonexistent title") == []


def test_refresh_and_cache(tmp_path):
    provider = FlingProvider(tmp_path)
    with patch("cheater.providers.fling.requests.get") as get:
        get.return_value.text = HTML
        provider.refresh_index()
        assert provider.search("Example")[0].provider == "FLiNG"
        assert get.call_count == 1


def test_failed_refresh_preserves_search(tmp_path):
    provider = FlingProvider(tmp_path)
    with patch("cheater.providers.fling.requests.get") as get:
        get.return_value.raise_for_status.side_effect = requests.HTTPError("403 Forbidden")
        with pytest.raises(requests.HTTPError):
            provider.refresh_index()
        assert provider.search("elden ring")


def test_partial_cache_does_not_hide_catalog(tmp_path):
    import json
    provider = FlingProvider(tmp_path)
    provider.cache.write_text(json.dumps([{"title": "Example", "url": "https://flingtrainer.com/trainer/example/"}]))
    assert provider.search("elden ring")
    assert provider.search("example")


def test_punctuation_normalized(tmp_path):
    provider = FlingProvider(tmp_path)
    assert provider.search("baldurs gate 3") == provider.search("Baldur's Gate 3")
