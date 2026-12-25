"""Search supported providers independently and retain per-provider errors."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

from .providers import FlingProvider, XiaoXingProvider, Trainer

PROVIDERS = {"FLiNG": FlingProvider, "XiaoXing": XiaoXingProvider}


@dataclass
class SearchBatch:
    provider: str
    results: list[Trainer]
    error: str | None = None


def search_providers(query, provider="All providers"):
    names = list(PROVIDERS) if provider == "All providers" else [provider]
    if any(name not in PROVIDERS for name in names):
        raise ValueError("Unknown trainer provider.")
    if not query.strip():
        return
    with ThreadPoolExecutor(max_workers=len(names)) as executor:
        pending = {executor.submit(PROVIDERS[name]().search, query): name for name in names}
        for future in as_completed(pending):
            name = pending[future]
            try:
                yield SearchBatch(name, future.result())
            except Exception as exc:
                yield SearchBatch(name, [], str(exc))


def search_all(query):
    """Return combined results. Use search_providers for per-provider errors."""
    return [result for batch in search_providers(query) for result in batch.results]
