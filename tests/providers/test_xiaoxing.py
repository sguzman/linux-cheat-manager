from unittest.mock import patch

from cheater.providers.xiaoxing import XiaoXingProvider


def test_search_filters_external_results():
    with patch("cheater.providers.xiaoxing.requests.get") as get:
        get.return_value.json.return_value = [
            {"title": "Game &amp; Trainer", "url": "https://www.xiaoxingjie.com/archives/1.html"},
            {"title": "Other", "url": "https://example.org/"},
        ]
        results = XiaoXingProvider().search("Game")
    assert len(results) == 1
    assert results[0].title == "Game & Trainer"
    assert results[0].provider == "XiaoXing"
