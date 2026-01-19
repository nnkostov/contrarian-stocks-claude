"""Yahoo Finance data fetcher with RapidAPI and yfinance support."""

from __future__ import annotations

import logging
import time
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING

import httpx
import pandas as pd
import yfinance as yf

from contrarian.models.stock import HolderInfo, Stock
from contrarian.universes.sectors import calculate_vs_sector

if TYPE_CHECKING:
    from contrarian.data.cache import StockCache

logger = logging.getLogger(__name__)


class InvalidTickerError(Exception):
    """Raised when a ticker symbol is not found or invalid."""

    def __init__(self, ticker: str) -> None:
        self.ticker = ticker
        super().__init__(f"Invalid or not found ticker: {ticker}")


class YahooFinanceClient:
    """Fetch stock data from Yahoo Finance via RapidAPI or yfinance library."""

    RAPIDAPI_HOST = "yahoo-finance15.p.rapidapi.com"
    RAPIDAPI_BASE_URL = f"https://{RAPIDAPI_HOST}/api/v1/markets/stock"

    def __init__(
        self,
        rapidapi_key: str | None = None,
        cache: StockCache | None = None,
    ) -> None:
        """Initialize the client.

        Args:
            rapidapi_key: Optional RapidAPI key for Yahoo Finance API.
                         If not provided, falls back to yfinance library.
            cache: Optional StockCache for caching responses.
        """
        self._rapidapi_key = rapidapi_key
        self._cache = cache
        self._last_request_time: float = 0.0

        if rapidapi_key:
            self._use_rapidapi = True
            self._min_interval = 2.0  # 30 requests/min = 2 seconds between requests
            self._rate_limit_desc = "30 req/min"
        else:
            self._use_rapidapi = False
            self._min_interval = 12.0  # 5 requests/min = 12 seconds between requests
            self._rate_limit_desc = "5 req/min"

        mode = "RapidAPI" if self._use_rapidapi else "yfinance library"
        logger.info(
            f"YahooFinanceClient initialized with {mode} ({self._rate_limit_desc})"
        )

    def _wait_for_rate_limit(self) -> None:
        """Wait if necessary to respect rate limits."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_interval:
            sleep_time = self._min_interval - elapsed
            logger.debug(f"Rate limiting: sleeping {sleep_time:.1f}s")
            time.sleep(sleep_time)

    def get_stock(self, ticker: str) -> Stock:
        """Fetch stock data for a ticker.

        Args:
            ticker: Stock ticker symbol (e.g., 'AAPL')

        Returns:
            Stock object with fetched data

        Raises:
            InvalidTickerError: If the ticker is not found or invalid
        """
        # Check cache first
        if self._cache:
            cached = self._cache.get_cached(ticker)
            if cached:
                logger.info(f"Cache hit for {ticker}")
                return cached

        self._wait_for_rate_limit()

        try:
            if self._use_rapidapi:
                stock = self._fetch_via_rapidapi(ticker)
            else:
                stock = self._fetch_via_yfinance(ticker)
        finally:
            self._last_request_time = time.time()

        # Store in cache
        if self._cache:
            self._cache.set_cached(stock)

        return stock

    def _fetch_via_rapidapi(self, ticker: str) -> Stock:
        """Fetch stock data via RapidAPI Yahoo Finance endpoint."""
        url = f"{self.RAPIDAPI_BASE_URL}/quotes"
        headers = {
            "X-RapidAPI-Key": self._rapidapi_key,
            "X-RapidAPI-Host": self.RAPIDAPI_HOST,
        }
        params = {"ticker": ticker}

        with httpx.Client() as client:
            response = client.get(url, headers=headers, params=params, timeout=30.0)

            if response.status_code == 404:
                raise InvalidTickerError(ticker)

            response.raise_for_status()
            data = response.json()

        if not data.get("body"):
            raise InvalidTickerError(ticker)

        quote = data["body"][0] if isinstance(data["body"], list) else data["body"]

        return Stock(
            ticker=ticker,
            price=float(quote.get("regularMarketPrice", 0)),
            market_cap=float(quote.get("marketCap", 0)),
            pe_ratio=self._safe_float(quote.get("trailingPE")),
            pb_ratio=self._safe_float(quote.get("priceToBook")),
            fifty_two_week_high=float(quote.get("fiftyTwoWeekHigh", 0)),
            fifty_two_week_low=float(quote.get("fiftyTwoWeekLow", 0)),
            analyst_buy=int(quote.get("recommendationMean", 0) <= 2),
            analyst_hold=int(2 < quote.get("recommendationMean", 0) <= 3),
            analyst_sell=int(quote.get("recommendationMean", 0) > 3),
            short_interest_pct=self._safe_float(quote.get("shortPercentOfFloat")),
            insider_ownership_pct=self._safe_float(quote.get("heldPercentInsiders")),
            institutional_ownership_pct=self._safe_float(quote.get("heldPercentInstitutions")),
            insider_buys=0,  # Not available in basic quote
            insider_sells=0,  # Not available in basic quote
            revenue_growth=self._safe_float(quote.get("revenueGrowth")),
            profit_margin=self._safe_float(quote.get("profitMargins")),
            fetched_at=datetime.now(),
        )

    def _fetch_via_yfinance(self, ticker: str) -> Stock:
        """Fetch stock data via yfinance library."""
        yf_ticker = yf.Ticker(ticker)
        info = yf_ticker.info

        # Check if ticker is valid
        if not info or info.get("regularMarketPrice") is None:
            # Try to get basic info - if this fails too, ticker is invalid
            if not info.get("shortName") and not info.get("longName"):
                raise InvalidTickerError(ticker)

        price = info.get("currentPrice") or info.get("regularMarketPrice") or 0
        market_cap = info.get("marketCap") or 0

        # Get analyst recommendations
        analyst_buy = 0
        analyst_hold = 0
        analyst_sell = 0

        try:
            recommendations = yf_ticker.recommendations
            if recommendations is not None and not recommendations.empty:
                # Get the most recent recommendations
                recent = recommendations.tail(1)
                if not recent.empty:
                    row = recent.iloc[0]
                    analyst_buy = int(row.get("strongBuy", 0)) + int(row.get("buy", 0))
                    analyst_hold = int(row.get("hold", 0))
                    analyst_sell = int(row.get("sell", 0)) + int(
                        row.get("strongSell", 0)
                    )
        except Exception:
            pass  # Recommendations not available for all tickers

        # Get insider transactions
        insider_buys = 0
        insider_sells = 0

        try:
            insider_transactions = yf_ticker.insider_transactions
            if insider_transactions is not None and not insider_transactions.empty:
                for _, txn in insider_transactions.iterrows():
                    shares = txn.get("Shares", 0) or 0
                    if shares > 0:
                        insider_buys += 1
                    elif shares < 0:
                        insider_sells += 1
        except Exception:
            pass  # Insider data not available for all tickers

        # Quick Win 5: Price changes
        price_change_1m, price_change_3m, price_change_6m, price_change_1y = (
            self._get_price_changes(yf_ticker, price)
        )

        # Quick Win 2: Earnings date
        next_earnings, days_to_earnings = self._get_earnings_date(yf_ticker)

        # Quick Win 1: IV percentile
        current_iv, iv_percentile = self._get_iv_percentile(yf_ticker)

        # Quick Win 3: Top holders
        top_holders = self._get_top_holders(yf_ticker)

        # Quick Win 6: Sector
        sector = info.get("sector")
        pe_ratio = self._safe_float(info.get("trailingPE"))
        pb_ratio = self._safe_float(info.get("priceToBook"))
        pe_vs_sector = calculate_vs_sector(pe_ratio, sector, "pe")
        pb_vs_sector = calculate_vs_sector(pb_ratio, sector, "pb")

        return Stock(
            ticker=ticker,
            price=float(price),
            market_cap=float(market_cap),
            pe_ratio=pe_ratio,
            pb_ratio=pb_ratio,
            fifty_two_week_high=float(info.get("fiftyTwoWeekHigh", 0)),
            fifty_two_week_low=float(info.get("fiftyTwoWeekLow", 0)),
            analyst_buy=analyst_buy,
            analyst_hold=analyst_hold,
            analyst_sell=analyst_sell,
            short_interest_pct=self._safe_float(info.get("shortPercentOfFloat")),
            insider_ownership_pct=self._safe_float(info.get("heldPercentInsiders")),
            institutional_ownership_pct=self._safe_float(info.get("heldPercentInstitutions")),
            insider_buys=insider_buys,
            insider_sells=insider_sells,
            revenue_growth=self._safe_float(info.get("revenueGrowth")),
            profit_margin=self._safe_float(info.get("profitMargins")),
            fetched_at=datetime.now(),
            price_change_1m=price_change_1m,
            price_change_3m=price_change_3m,
            price_change_6m=price_change_6m,
            price_change_1y=price_change_1y,
            next_earnings_date=next_earnings,
            days_to_earnings=days_to_earnings,
            current_iv=current_iv,
            iv_percentile=iv_percentile,
            top_holders=top_holders,
            sector=sector,
            pe_vs_sector=pe_vs_sector,
            pb_vs_sector=pb_vs_sector,
        )

    def _get_price_changes(
        self, yf_ticker: yf.Ticker, current_price: float
    ) -> tuple[float | None, float | None, float | None, float | None]:
        """Calculate price changes over 1M, 3M, 6M, 1Y."""
        try:
            hist = yf_ticker.history(period="1y")
            if hist.empty:
                return None, None, None, None

            def get_change(days_ago: int) -> float | None:
                target_date = datetime.now() - timedelta(days=days_ago)
                # Find closest date in history
                hist_dates = hist.index.to_pydatetime()
                # Remove timezone info for comparison
                target_naive = target_date.replace(tzinfo=None)
                diffs = [abs((d.replace(tzinfo=None) - target_naive).total_seconds()) for d in hist_dates]
                closest_idx = diffs.index(min(diffs))
                old_price = hist.iloc[closest_idx]["Close"]
                if old_price > 0:
                    return ((current_price - old_price) / old_price) * 100
                return None

            return (
                get_change(30),   # 1 month
                get_change(90),   # 3 months
                get_change(180),  # 6 months
                get_change(365),  # 1 year
            )
        except Exception as e:
            logger.debug(f"Could not get price changes: {e}")
            return None, None, None, None

    def _get_earnings_date(self, yf_ticker: yf.Ticker) -> tuple[date | None, int | None]:
        """Get next earnings date and days until earnings."""
        try:
            calendar = yf_ticker.calendar
            if calendar is None:
                return None, None

            # Handle different calendar formats
            earnings_date = None
            if isinstance(calendar, dict):
                earnings_date = calendar.get("Earnings Date")
                if isinstance(earnings_date, list) and earnings_date:
                    earnings_date = earnings_date[0]
            elif isinstance(calendar, pd.DataFrame) and not calendar.empty:
                if "Earnings Date" in calendar.columns:
                    earnings_date = calendar["Earnings Date"].iloc[0]

            if earnings_date is None:
                return None, None

            # Convert to date
            if isinstance(earnings_date, pd.Timestamp):
                earnings_date = earnings_date.date()
            elif isinstance(earnings_date, datetime):
                earnings_date = earnings_date.date()

            # Calculate days until earnings
            today = date.today()
            days = (earnings_date - today).days

            return earnings_date, days if days >= 0 else None
        except Exception as e:
            logger.debug(f"Could not get earnings date: {e}")
            return None, None

    def _get_iv_percentile(self, yf_ticker: yf.Ticker) -> tuple[float | None, int | None]:
        """Get current IV and IV percentile from options data."""
        try:
            # Get available expiration dates
            expirations = yf_ticker.options
            if not expirations:
                return None, None

            # Get nearest expiration
            nearest_exp = expirations[0]
            chain = yf_ticker.option_chain(nearest_exp)

            if chain.calls.empty or chain.puts.empty:
                return None, None

            # Get ATM options (closest to current price)
            info = yf_ticker.info
            current_price = info.get("currentPrice") or info.get("regularMarketPrice", 0)

            # Find ATM call and put
            calls = chain.calls
            puts = chain.puts

            atm_call_idx = (calls["strike"] - current_price).abs().idxmin()
            atm_put_idx = (puts["strike"] - current_price).abs().idxmin()

            call_iv = calls.loc[atm_call_idx, "impliedVolatility"]
            put_iv = puts.loc[atm_put_idx, "impliedVolatility"]

            current_iv = (call_iv + put_iv) / 2

            # For IV percentile, we'd need historical IV data
            # Approximation: use 52-week high/low IV from available data
            # This is simplified - in production you'd track historical IV
            all_ivs = pd.concat([calls["impliedVolatility"], puts["impliedVolatility"]])
            iv_min = all_ivs.min()
            iv_max = all_ivs.max()

            if iv_max > iv_min:
                iv_percentile = int(((current_iv - iv_min) / (iv_max - iv_min)) * 100)
                iv_percentile = max(0, min(100, iv_percentile))
            else:
                iv_percentile = 50

            return float(current_iv), iv_percentile
        except Exception as e:
            logger.debug(f"Could not get IV data: {e}")
            return None, None

    def _get_top_holders(self, yf_ticker: yf.Ticker) -> list[HolderInfo]:
        """Get top 5 institutional holders."""
        try:
            holders = yf_ticker.institutional_holders
            if holders is None or holders.empty:
                return []

            top_holders = []
            for _, row in holders.head(5).iterrows():
                holder = HolderInfo(
                    name=str(row.get("Holder", "Unknown")),
                    shares=int(row.get("Shares", 0)),
                    pct_held=float(row.get("pctHeld", 0) or 0),
                    change_pct=self._safe_float(row.get("pctChange")),
                )
                top_holders.append(holder)

            return top_holders
        except Exception as e:
            logger.debug(f"Could not get holders: {e}")
            return []

    @staticmethod
    def _safe_float(value: object) -> float | None:
        """Safely convert a value to float, returning None if not possible."""
        if value is None:
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None
