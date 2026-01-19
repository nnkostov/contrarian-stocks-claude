"""StockTwits sentiment fetcher."""

from contrarian.models.sentiment import SentimentData


class StockTwitsFetcher:
    """Fetch sentiment data from StockTwits."""

    def __init__(self) -> None:
        self.base_url = "https://api.stocktwits.com/api/2"

    def get_sentiment(self, ticker: str) -> SentimentData:
        """Fetch StockTwits sentiment for a ticker."""
        # TODO: Implement StockTwits API
        return SentimentData(ticker=ticker, sources=["stocktwits"])
