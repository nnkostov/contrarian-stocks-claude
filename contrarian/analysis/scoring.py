"""Combined contrarian scoring module."""

import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Literal

from contrarian.analysis.fundamentals import FundamentalResult, calculate_fundamental_score
from contrarian.analysis.sentiment import SentimentResult, calculate_sentiment_score
from contrarian.models.stock import Stock

logger = logging.getLogger(__name__)


@dataclass
class ContrarianResult:
    """Combined contrarian analysis result."""

    ticker: str
    contrarian_score: float  # 0-100
    sentiment: SentimentResult
    fundamentals: FundamentalResult
    signal: Literal["CONTRARIAN_LONG", "CONTRARIAN_SHORT", "WATCH", "NEUTRAL"]
    summary: str  # one-line explanation


def calculate_contrarian_score(stock: Stock) -> ContrarianResult:
    """Calculate combined contrarian score from sentiment and fundamentals.

    Args:
        stock: Stock object with all data

    Returns:
        ContrarianResult with combined analysis
    """
    # Get sentiment analysis
    sentiment = calculate_sentiment_score(stock)

    # Get fundamental analysis based on sentiment position
    fundamentals = calculate_fundamental_score(stock, sentiment.position)

    # Calculate combined score (50% sentiment, 50% fundamentals)
    contrarian_score = (sentiment.concentration_score * 0.5) + (fundamentals.divergence_score * 0.5)

    # Determine signal
    signal = _determine_signal(sentiment.position, contrarian_score)

    # Generate summary
    summary = _generate_summary(stock.ticker, sentiment, fundamentals, signal)

    return ContrarianResult(
        ticker=stock.ticker,
        contrarian_score=contrarian_score,
        sentiment=sentiment,
        fundamentals=fundamentals,
        signal=signal,
        summary=summary,
    )


def _determine_signal(
    position: Literal["crowded_long", "crowded_short", "neutral"],
    score: float,
) -> Literal["CONTRARIAN_LONG", "CONTRARIAN_SHORT", "WATCH", "NEUTRAL"]:
    """Determine the contrarian signal based on position and score."""
    if score > 70:
        if position == "crowded_short":
            return "CONTRARIAN_LONG"
        elif position == "crowded_long":
            return "CONTRARIAN_SHORT"
    if score >= 50:
        return "WATCH"
    return "NEUTRAL"


def _generate_summary(
    ticker: str,
    sentiment: SentimentResult,
    fundamentals: FundamentalResult,
    signal: Literal["CONTRARIAN_LONG", "CONTRARIAN_SHORT", "WATCH", "NEUTRAL"],
) -> str:
    """Generate a one-line summary of the contrarian analysis."""
    if signal == "CONTRARIAN_LONG":
        # Extract short interest from signals if available
        short_info = ""
        for s in sentiment.signals:
            if "Short interest" in s:
                short_info = s.split("(")[0].strip()
                break
        fundamental_strength = fundamentals.signals[0] if fundamentals.signals else "solid fundamentals"
        return f"{ticker}: {short_info or 'Heavily shorted'} with {fundamental_strength.lower()} - potential contrarian long"

    elif signal == "CONTRARIAN_SHORT":
        analyst_info = ""
        for s in sentiment.signals:
            if "analyst" in s.lower():
                analyst_info = s.split("(")[0].strip()
                break
        fundamental_weakness = fundamentals.signals[0] if fundamentals.signals else "weak fundamentals"
        return f"{ticker}: {analyst_info or 'Crowded long'} but {fundamental_weakness.lower()} - caution advised"

    elif signal == "WATCH":
        return f"{ticker}: Moderate contrarian signal - monitoring for stronger setup"

    else:
        return f"{ticker}: No significant contrarian opportunity"


# Rate limiting for parallel screening
_rate_limit_lock = threading.Lock()
_last_request_time = 0.0
_REQUEST_DELAY = 0.5  # seconds between requests


def _rate_limited_fetch(ticker: str) -> ContrarianResult | None:
    """Fetch and score a single ticker with rate limiting."""
    from contrarian.data import InvalidTickerError, fetch_stock

    global _last_request_time

    # Rate limiting
    with _rate_limit_lock:
        elapsed = time.time() - _last_request_time
        if elapsed < _REQUEST_DELAY:
            time.sleep(_REQUEST_DELAY - elapsed)
        _last_request_time = time.time()

    try:
        # Disable cache for thread safety (SQLite not thread-safe)
        stock = fetch_stock(ticker, use_cache=False)
        return calculate_contrarian_score(stock)
    except InvalidTickerError:
        logger.warning(f"Invalid ticker: {ticker}")
        return None
    except Exception as e:
        logger.warning(f"Error fetching {ticker}: {e}")
        return None


def screen_universe(
    tickers: list[str],
    min_score: float = 0,
    max_workers: int = 5,
    progress_callback: Callable[[str, int, int], None] | None = None,
) -> list[ContrarianResult]:
    """Screen multiple stocks in parallel with rate limiting.

    Args:
        tickers: List of ticker symbols to screen
        min_score: Minimum contrarian_score to include in results (default: 0)
        max_workers: Number of parallel threads (default: 5)
        progress_callback: Optional callback(ticker, completed, total) for progress updates

    Returns:
        List of ContrarianResult sorted by contrarian_score descending
    """
    results: list[ContrarianResult] = []
    total = len(tickers)
    completed = 0

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        future_to_ticker = {
            executor.submit(_rate_limited_fetch, ticker): ticker for ticker in tickers
        }

        # Process completed tasks as they finish
        for future in as_completed(future_to_ticker):
            ticker = future_to_ticker[future]
            completed += 1

            try:
                result = future.result()
                if result is not None and result.contrarian_score >= min_score:
                    results.append(result)
            except Exception as e:
                logger.warning(f"Error processing {ticker}: {e}")

            # Call progress callback if provided
            if progress_callback:
                progress_callback(ticker, completed, total)

    # Sort by contrarian_score descending
    results.sort(key=lambda r: r.contrarian_score, reverse=True)

    return results
