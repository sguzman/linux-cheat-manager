from unittest.mock import patch

from cheater.providers import Trainer
from cheater.search import search_providers


def test_all_providers_return_independently():
    with patch("cheater.search.FlingProvider.search", return_value=[Trainer("Game", "https://flingtrainer.com/trainer/game/", "FLiNG")]), \
         patch("cheater.search.XiaoXingProvider.search", side_effect=RuntimeError("offline")):
        batches = {batch.provider: batch for batch in search_providers("Game")}
    assert batches["FLiNG"].results[0].title == "Game"
    assert batches["XiaoXing"].error == "offline"


def test_individual_provider_does_not_query_others():
    with patch("cheater.search.XiaoXingProvider.search", side_effect=AssertionError("unexpected")):
        batches = list(search_providers("Elden Ring", "FLiNG"))
    assert len(batches) == 1
    assert batches[0].results
