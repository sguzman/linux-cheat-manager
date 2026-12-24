from unittest.mock import patch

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


def test_search_and_cache(tmp_path):
    provider = FlingProvider(tmp_path)
    with patch("cheater.providers.fling.requests.get") as get:
        get.return_value.text = HTML
        assert provider.search("Example")[0].provider == "FLiNG"
        assert provider.search("missing") == []
        assert get.call_count == 1
