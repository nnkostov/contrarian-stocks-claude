"""Caching layer for stock data."""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

from sqlite_utils import Database

from contrarian.config import CACHE_DB, CACHE_TTL, DATA_DIR
from contrarian.models.stock import HolderInfo, Stock

if TYPE_CHECKING:
    from contrarian.data.finviz import FinvizData

logger = logging.getLogger(__name__)


class StockCache:
    """SQLite-based cache for Stock data."""

    def __init__(self, db_path: Path | None = None) -> None:
        """Initialize the cache.

        Args:
            db_path: Optional path to the SQLite database.
                    Defaults to project's data/cache.db
        """
        self.db_path = db_path or CACHE_DB
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.db = Database(self.db_path)
        self._init_tables()
        logger.info(f"StockCache initialized at {self.db_path}")

    def _init_tables(self) -> None:
        """Initialize cache tables."""
        # Drop and recreate stocks table to handle schema changes
        if "stocks" in self.db.table_names():
            # Check if table has new columns by checking for price_change_1m
            columns = {col.name for col in self.db["stocks"].columns}
            if "price_change_1m" not in columns:
                self.db["stocks"].drop()

        if "stocks" not in self.db.table_names():
            self.db["stocks"].create(
                {
                    "ticker": str,
                    "price": float,
                    "market_cap": float,
                    "pe_ratio": float,
                    "pb_ratio": float,
                    "fifty_two_week_high": float,
                    "fifty_two_week_low": float,
                    "analyst_buy": int,
                    "analyst_hold": int,
                    "analyst_sell": int,
                    "short_interest_pct": float,
                    "insider_ownership_pct": float,
                    "institutional_ownership_pct": float,
                    "insider_buys": int,
                    "insider_sells": int,
                    "revenue_growth": float,
                    "profit_margin": float,
                    "fetched_at": str,
                    "expires_at": str,
                    # Quick Win 5: Price Context
                    "price_change_1m": float,
                    "price_change_3m": float,
                    "price_change_6m": float,
                    "price_change_1y": float,
                    # Quick Win 2: Earnings
                    "next_earnings_date": str,
                    "days_to_earnings": int,
                    # Quick Win 1: IV Percentile
                    "current_iv": float,
                    "iv_percentile": int,
                    # Quick Win 3: Top Holders (stored as JSON)
                    "top_holders_json": str,
                    # Quick Win 6: Sector
                    "sector": str,
                    "pe_vs_sector": float,
                    "pb_vs_sector": float,
                },
                pk="ticker",
            )

        if "finviz" not in self.db.table_names():
            self.db["finviz"].create(
                {
                    "ticker": str,
                    "short_interest_pct": float,
                    "insider_ownership_pct": float,
                    "institutional_ownership_pct": float,
                    "insider_buys": int,
                    "insider_sells": int,
                    "fetched_at": str,
                    "expires_at": str,
                },
                pk="ticker",
            )

    def get_cached(self, ticker: str) -> Stock | None:
        """Get cached Stock if not expired.

        Args:
            ticker: Stock ticker symbol

        Returns:
            Stock object if cached and not expired, None otherwise
        """
        try:
            row = self.db["stocks"].get(ticker.upper())
            if row and datetime.fromisoformat(row["expires_at"]) > datetime.now():
                logger.debug(f"Cache hit for {ticker}")

                # Parse top holders from JSON
                top_holders = []
                if row.get("top_holders_json"):
                    holders_data = json.loads(row["top_holders_json"])
                    top_holders = [HolderInfo(**h) for h in holders_data]

                # Parse earnings date
                next_earnings_date = None
                if row.get("next_earnings_date"):
                    next_earnings_date = date.fromisoformat(row["next_earnings_date"])

                return Stock(
                    ticker=row["ticker"],
                    price=row["price"],
                    market_cap=row["market_cap"],
                    pe_ratio=row["pe_ratio"],
                    pb_ratio=row["pb_ratio"],
                    fifty_two_week_high=row["fifty_two_week_high"],
                    fifty_two_week_low=row["fifty_two_week_low"],
                    analyst_buy=row["analyst_buy"],
                    analyst_hold=row["analyst_hold"],
                    analyst_sell=row["analyst_sell"],
                    short_interest_pct=row["short_interest_pct"],
                    insider_ownership_pct=row["insider_ownership_pct"],
                    institutional_ownership_pct=row["institutional_ownership_pct"],
                    insider_buys=row["insider_buys"],
                    insider_sells=row["insider_sells"],
                    revenue_growth=row["revenue_growth"],
                    profit_margin=row["profit_margin"],
                    fetched_at=datetime.fromisoformat(row["fetched_at"]),
                    # Quick Win 5: Price Context
                    price_change_1m=row.get("price_change_1m"),
                    price_change_3m=row.get("price_change_3m"),
                    price_change_6m=row.get("price_change_6m"),
                    price_change_1y=row.get("price_change_1y"),
                    # Quick Win 2: Earnings
                    next_earnings_date=next_earnings_date,
                    days_to_earnings=row.get("days_to_earnings"),
                    # Quick Win 1: IV Percentile
                    current_iv=row.get("current_iv"),
                    iv_percentile=row.get("iv_percentile"),
                    # Quick Win 3: Top Holders
                    top_holders=top_holders,
                    # Quick Win 6: Sector
                    sector=row.get("sector"),
                    pe_vs_sector=row.get("pe_vs_sector"),
                    pb_vs_sector=row.get("pb_vs_sector"),
                )
            logger.debug(f"Cache miss for {ticker}")
        except Exception:
            logger.debug(f"Cache miss for {ticker} (not found)")
        return None

    def set_cached(self, stock: Stock) -> None:
        """Cache a Stock with TTL.

        Args:
            stock: Stock object to cache
        """
        expires_at = datetime.now() + timedelta(seconds=CACHE_TTL)

        # Serialize top holders to JSON
        top_holders_json = None
        if stock.top_holders:
            top_holders_json = json.dumps([
                {
                    "name": h.name,
                    "shares": h.shares,
                    "pct_held": h.pct_held,
                    "change_pct": h.change_pct,
                }
                for h in stock.top_holders
            ])

        # Serialize earnings date
        next_earnings_str = None
        if stock.next_earnings_date:
            next_earnings_str = stock.next_earnings_date.isoformat()

        self.db["stocks"].upsert(
            {
                "ticker": stock.ticker.upper(),
                "price": stock.price,
                "market_cap": stock.market_cap,
                "pe_ratio": stock.pe_ratio,
                "pb_ratio": stock.pb_ratio,
                "fifty_two_week_high": stock.fifty_two_week_high,
                "fifty_two_week_low": stock.fifty_two_week_low,
                "analyst_buy": stock.analyst_buy,
                "analyst_hold": stock.analyst_hold,
                "analyst_sell": stock.analyst_sell,
                "short_interest_pct": stock.short_interest_pct,
                "insider_ownership_pct": stock.insider_ownership_pct,
                "institutional_ownership_pct": stock.institutional_ownership_pct,
                "insider_buys": stock.insider_buys,
                "insider_sells": stock.insider_sells,
                "revenue_growth": stock.revenue_growth,
                "profit_margin": stock.profit_margin,
                "fetched_at": stock.fetched_at.isoformat(),
                "expires_at": expires_at.isoformat(),
                # Quick Win 5: Price Context
                "price_change_1m": stock.price_change_1m,
                "price_change_3m": stock.price_change_3m,
                "price_change_6m": stock.price_change_6m,
                "price_change_1y": stock.price_change_1y,
                # Quick Win 2: Earnings
                "next_earnings_date": next_earnings_str,
                "days_to_earnings": stock.days_to_earnings,
                # Quick Win 1: IV Percentile
                "current_iv": stock.current_iv,
                "iv_percentile": stock.iv_percentile,
                # Quick Win 3: Top Holders
                "top_holders_json": top_holders_json,
                # Quick Win 6: Sector
                "sector": stock.sector,
                "pe_vs_sector": stock.pe_vs_sector,
                "pb_vs_sector": stock.pb_vs_sector,
            },
            pk="ticker",
        )
        logger.debug(f"Cached {stock.ticker} until {expires_at}")

    def clear_cache(self) -> None:
        """Clear all cached data."""
        self.db["stocks"].delete_where()
        self.db["finviz"].delete_where()
        logger.info("Cache cleared")

    def get_cached_finviz(self, ticker: str) -> FinvizData | None:
        """Get cached FinvizData if not expired.

        Args:
            ticker: Stock ticker symbol

        Returns:
            FinvizData object if cached and not expired, None otherwise
        """
        # Import here to avoid circular imports
        from contrarian.data.finviz import FinvizData

        try:
            row = self.db["finviz"].get(ticker.upper())
            if row and datetime.fromisoformat(row["expires_at"]) > datetime.now():
                logger.debug(f"Finviz cache hit for {ticker}")
                return FinvizData(
                    ticker=row["ticker"],
                    short_interest_pct=row["short_interest_pct"],
                    insider_ownership_pct=row["insider_ownership_pct"],
                    institutional_ownership_pct=row["institutional_ownership_pct"],
                    insider_buys=row["insider_buys"],
                    insider_sells=row["insider_sells"],
                    fetched_at=datetime.fromisoformat(row["fetched_at"]),
                )
            logger.debug(f"Finviz cache miss for {ticker}")
        except Exception:
            logger.debug(f"Finviz cache miss for {ticker} (not found)")
        return None

    def set_cached_finviz(self, data: FinvizData) -> None:
        """Cache FinvizData with TTL.

        Args:
            data: FinvizData object to cache
        """
        expires_at = datetime.now() + timedelta(seconds=CACHE_TTL)
        self.db["finviz"].upsert(
            {
                "ticker": data.ticker.upper(),
                "short_interest_pct": data.short_interest_pct,
                "insider_ownership_pct": data.insider_ownership_pct,
                "institutional_ownership_pct": data.institutional_ownership_pct,
                "insider_buys": data.insider_buys,
                "insider_sells": data.insider_sells,
                "fetched_at": data.fetched_at.isoformat(),
                "expires_at": expires_at.isoformat(),
            },
            pk="ticker",
        )
        logger.debug(f"Cached Finviz data for {data.ticker} until {expires_at}")


# Backward compatibility alias
Cache = StockCache
