"""Finviz data fetcher with Elite API and web scraping support."""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

import httpx
from bs4 import BeautifulSoup

from contrarian.data.yahoo import InvalidTickerError

if TYPE_CHECKING:
    from contrarian.data.cache import StockCache

logger = logging.getLogger(__name__)


@dataclass
class FinvizData:
    """Data fetched from Finviz for a stock."""

    ticker: str
    short_interest_pct: float | None
    insider_ownership_pct: float | None
    institutional_ownership_pct: float | None
    insider_buys: int
    insider_sells: int
    fetched_at: datetime


class FinvizClient:
    """Fetch stock data from Finviz via Elite API or web scraping."""

    ELITE_API_URL = "https://elite.finviz.com/api.ashx"
    QUOTE_URL = "https://finviz.com/quote.ashx"

    # Common browser headers to avoid being blocked
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }

    def __init__(
        self,
        api_key: str | None = None,
        cache: StockCache | None = None,
    ) -> None:
        """Initialize the client.

        Args:
            api_key: Optional Finviz Elite API key.
                    If not provided, falls back to web scraping.
            cache: Optional StockCache for caching responses.
        """
        self._api_key = api_key
        self._cache = cache
        self._last_request_time: float = 0.0

        if api_key:
            self._use_api = True
            self._min_interval = 1.0  # 60 requests/min = 1 second between requests
            self._rate_limit_desc = "60 req/min"
        else:
            self._use_api = False
            self._min_interval = 3.0  # ~20 requests/min for scraping
            self._rate_limit_desc = "20 req/min"

        mode = "Elite API" if self._use_api else "web scraping"
        logger.info(f"FinvizClient initialized with {mode} ({self._rate_limit_desc})")

    def _wait_for_rate_limit(self) -> None:
        """Wait if necessary to respect rate limits."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_interval:
            sleep_time = self._min_interval - elapsed
            logger.debug(f"Rate limiting: sleeping {sleep_time:.1f}s")
            time.sleep(sleep_time)

    def get_stock_data(self, ticker: str) -> FinvizData:
        """Fetch Finviz data for a ticker.

        Args:
            ticker: Stock ticker symbol (e.g., 'AAPL')

        Returns:
            FinvizData object with fetched data

        Raises:
            InvalidTickerError: If the ticker is not found or invalid
        """
        # Check cache first
        if self._cache:
            cached = self._cache.get_cached_finviz(ticker)
            if cached:
                logger.info(f"Cache hit for Finviz {ticker}")
                return cached

        self._wait_for_rate_limit()

        try:
            if self._use_api:
                data = self._fetch_via_api(ticker)
            else:
                data = self._fetch_via_scraping(ticker)
        finally:
            self._last_request_time = time.time()

        # Store in cache
        if self._cache:
            self._cache.set_cached_finviz(data)

        return data

    def _fetch_via_api(self, ticker: str) -> FinvizData:
        """Fetch data via Finviz Elite API."""
        params = {"t": ticker, "apikey": self._api_key}

        with httpx.Client() as client:
            response = client.get(
                self.ELITE_API_URL, params=params, headers=self.HEADERS, timeout=30.0
            )

            if response.status_code == 404:
                raise InvalidTickerError(ticker)

            response.raise_for_status()
            data = response.json()

        if not data:
            raise InvalidTickerError(ticker)

        return FinvizData(
            ticker=ticker,
            short_interest_pct=self._parse_percent(data.get("Short Float")),
            insider_ownership_pct=self._parse_percent(data.get("Insider Own")),
            institutional_ownership_pct=self._parse_percent(data.get("Inst Own")),
            insider_buys=int(data.get("Insider Trans", 0) or 0),
            insider_sells=0,  # API doesn't split buys/sells
            fetched_at=datetime.now(),
        )

    def _fetch_via_scraping(self, ticker: str) -> FinvizData:
        """Fetch data by scraping the Finviz quote page."""
        url = f"{self.QUOTE_URL}?t={ticker}&p=d"

        with httpx.Client() as client:
            response = client.get(url, headers=self.HEADERS, timeout=30.0)

            if response.status_code == 404:
                raise InvalidTickerError(ticker)

            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        # Check if ticker is valid - look for error message
        error_msg = soup.find("td", string=re.compile(r"not found", re.I))
        if error_msg:
            raise InvalidTickerError(ticker)

        # Parse the snapshot table
        metrics = self._parse_snapshot_table(soup)

        # Get insider transactions from the insider trading table if available
        insider_buys, insider_sells = self._parse_insider_transactions(soup)

        return FinvizData(
            ticker=ticker,
            short_interest_pct=self._parse_percent(metrics.get("Short Float")),
            insider_ownership_pct=self._parse_percent(metrics.get("Insider Own")),
            institutional_ownership_pct=self._parse_percent(metrics.get("Inst Own")),
            insider_buys=insider_buys,
            insider_sells=insider_sells,
            fetched_at=datetime.now(),
        )

    def _parse_snapshot_table(self, soup: BeautifulSoup) -> dict[str, str]:
        """Parse the snapshot table to extract metrics."""
        metrics: dict[str, str] = {}

        # Find all tables with snapshot data
        tables = soup.find_all("table", class_="snapshot-table2")

        for table in tables:
            rows = table.find_all("tr")
            for row in rows:
                cells = row.find_all("td")
                # Cells alternate: label, value, label, value, ...
                for i in range(0, len(cells) - 1, 2):
                    label = cells[i].get_text(strip=True)
                    value = cells[i + 1].get_text(strip=True)
                    if label:
                        metrics[label] = value

        return metrics

    def _parse_insider_transactions(self, soup: BeautifulSoup) -> tuple[int, int]:
        """Parse insider transactions to count buys and sells."""
        buys = 0
        sells = 0

        # Look for insider trading table
        insider_table = soup.find("table", id="insider-trading-table")
        if not insider_table:
            return buys, sells

        rows = insider_table.find_all("tr")[1:]  # Skip header row
        for row in rows:
            cells = row.find_all("td")
            if len(cells) >= 5:
                transaction_type = cells[4].get_text(strip=True).lower()
                if "buy" in transaction_type:
                    buys += 1
                elif "sale" in transaction_type or "sell" in transaction_type:
                    sells += 1

        return buys, sells

    @staticmethod
    def _parse_percent(value: str | None) -> float | None:
        """Parse a percentage string to a float (e.g., '5.50%' -> 0.055)."""
        if value is None:
            return None

        try:
            # Remove % sign and any whitespace
            cleaned = value.replace("%", "").replace(",", "").strip()
            if cleaned == "-" or not cleaned:
                return None
            return float(cleaned) / 100
        except (ValueError, AttributeError):
            return None
