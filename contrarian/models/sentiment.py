"""Sentiment data model."""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class SentimentData:
    """Aggregated sentiment data for a stock."""

    ticker: str
    stocktwits_score: float | None = None
    stocktwits_messages: int = 0
    analyst_rating: str | None = None
    analyst_target: float | None = None
    short_interest: float | None = None
    sources: list[str] = field(default_factory=list)
    last_updated: datetime | None = None

    @property
    def composite_score(self) -> float | None:
        """Calculate composite sentiment score from StockTwits."""
        if self.stocktwits_score is not None:
            return self.stocktwits_score
        return None
