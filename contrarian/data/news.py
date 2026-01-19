"""News fetcher for stock headlines using Google News RSS."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

import feedparser
import httpx

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


@dataclass
class NewsItem:
    """A news article about a stock."""

    title: str
    source: str
    published: datetime | None
    link: str


class NewsFetcher:
    """Fetch news headlines for stocks from Google News RSS."""

    GOOGLE_NEWS_RSS_URL = "https://news.google.com/rss/search"

    def __init__(self) -> None:
        """Initialize the news fetcher."""
        pass

    def get_headlines(self, ticker: str, max_results: int = 10) -> list[NewsItem]:
        """Fetch recent news headlines for a stock ticker.

        Args:
            ticker: Stock ticker symbol (e.g., 'AAPL')
            max_results: Maximum number of headlines to return

        Returns:
            List of NewsItem objects with headline information
        """
        try:
            # Search for stock ticker news
            query = f"{ticker} stock"
            url = f"{self.GOOGLE_NEWS_RSS_URL}?q={query}&hl=en-US&gl=US&ceid=US:en"

            # Fetch the RSS feed
            with httpx.Client() as client:
                response = client.get(url, timeout=10.0)
                response.raise_for_status()

            # Parse the RSS feed
            feed = feedparser.parse(response.text)

            headlines = []
            for entry in feed.entries[:max_results]:
                # Parse publication date
                published = None
                if hasattr(entry, "published_parsed") and entry.published_parsed:
                    try:
                        published = datetime(*entry.published_parsed[:6])
                    except (TypeError, ValueError):
                        pass

                # Extract source from title (format: "Title - Source")
                title = entry.get("title", "")
                source = ""
                if " - " in title:
                    parts = title.rsplit(" - ", 1)
                    title = parts[0]
                    source = parts[1] if len(parts) > 1 else ""

                headlines.append(
                    NewsItem(
                        title=title,
                        source=source,
                        published=published,
                        link=entry.get("link", ""),
                    )
                )

            logger.info(f"Fetched {len(headlines)} headlines for {ticker}")
            return headlines

        except Exception as e:
            logger.warning(f"Failed to fetch news for {ticker}: {e}")
            return []
