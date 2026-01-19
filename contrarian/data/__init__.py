"""Data fetching modules for Contrarian Screener."""

import logging
from dataclasses import replace

from contrarian.data.cache import Cache, StockCache
from contrarian.data.finviz import FinvizClient, FinvizData
from contrarian.data.stocktwits import StockTwitsFetcher
from contrarian.data.yahoo import InvalidTickerError, YahooFinanceClient
from contrarian.models.stock import Stock

logger = logging.getLogger(__name__)

# Module-level cache singleton
_cache: StockCache | None = None


def _get_cache() -> StockCache:
    """Get or create the module-level cache singleton."""
    global _cache
    if _cache is None:
        _cache = StockCache()
    return _cache


def fetch_stock(ticker: str, use_cache: bool = True) -> Stock:
    """Fetch stock data from all sources, combining into single Stock object.

    Args:
        ticker: Stock ticker symbol (e.g., 'AAPL')
        use_cache: Whether to check/use cache (default: True)

    Returns:
        Stock object with combined data from all sources

    Raises:
        InvalidTickerError: If the ticker is not found
    """
    cache = _get_cache()

    # Check cache first
    if use_cache:
        cached = cache.get_cached(ticker)
        if cached:
            logger.info(f"Cache hit for {ticker}")
            return cached

    # Fetch from Yahoo Finance (primary source)
    yahoo_client = YahooFinanceClient()
    stock = yahoo_client.get_stock(ticker)

    # Fetch from Finviz (supplementary source)
    try:
        finviz_client = FinvizClient()
        finviz_data = finviz_client.get_stock_data(ticker)

        # Merge Finviz data into Stock (prefer Finviz for ownership/short interest)
        stock = replace(
            stock,
            short_interest_pct=finviz_data.short_interest_pct or stock.short_interest_pct,
            insider_ownership_pct=finviz_data.insider_ownership_pct or stock.insider_ownership_pct,
            institutional_ownership_pct=finviz_data.institutional_ownership_pct or stock.institutional_ownership_pct,
            insider_buys=finviz_data.insider_buys or stock.insider_buys,
            insider_sells=finviz_data.insider_sells or stock.insider_sells,
        )
        logger.debug(f"Merged Finviz data for {ticker}")
    except Exception as e:
        logger.warning(f"Failed to fetch Finviz data for {ticker}: {e}")
        # Continue with Yahoo data only

    # Cache the merged result
    if use_cache:
        cache.set_cached(stock)

    return stock


__all__ = [
    "Cache",
    "fetch_stock",
    "FinvizClient",
    "FinvizData",
    "InvalidTickerError",
    "StockCache",
    "StockTwitsFetcher",
    "YahooFinanceClient",
]
