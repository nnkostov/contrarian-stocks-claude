"""Stock data model."""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal


@dataclass
class HolderInfo:
    """Information about an institutional holder."""

    name: str
    shares: int
    pct_held: float
    change_pct: float | None = None


@dataclass
class Stock:
    """Represents a stock with price, fundamental, and sentiment data."""

    ticker: str
    price: float
    market_cap: float
    pe_ratio: float | None
    pb_ratio: float | None
    fifty_two_week_high: float
    fifty_two_week_low: float
    analyst_buy: int
    analyst_hold: int
    analyst_sell: int
    short_interest_pct: float | None
    insider_ownership_pct: float | None
    institutional_ownership_pct: float | None
    insider_buys: int
    insider_sells: int
    revenue_growth: float | None
    profit_margin: float | None
    fetched_at: datetime

    # Quick Win 5: Price Context
    price_change_1m: float | None = None
    price_change_3m: float | None = None
    price_change_6m: float | None = None
    price_change_1y: float | None = None

    # Quick Win 2: Earnings
    next_earnings_date: date | None = None
    days_to_earnings: int | None = None

    # Quick Win 1: IV Percentile
    current_iv: float | None = None
    iv_percentile: int | None = None

    # Quick Win 3: Top Holders
    top_holders: list[HolderInfo] = field(default_factory=list)

    # Quick Win 6: Sector
    sector: str | None = None
    pe_vs_sector: float | None = None
    pb_vs_sector: float | None = None

    # Quick Win 4: News Sentiment
    news_sentiment: Literal["bullish", "bearish", "neutral", "mixed"] | None = None
    news_narrative: str | None = None
