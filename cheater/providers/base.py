"""A trainer search result shared by supported providers."""
from dataclasses import dataclass


@dataclass
class Trainer:
    title: str
    url: str
    provider: str
