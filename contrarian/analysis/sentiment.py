"""Sentiment analysis module."""

from dataclasses import dataclass, field
from typing import Literal

from contrarian.models.sentiment import SentimentData
from contrarian.models.stock import Stock


@dataclass
class SentimentResult:
    """Result of sentiment analysis for a stock."""

    concentration_score: float  # 0-100, higher = more extreme positioning
    position: Literal["crowded_long", "crowded_short", "neutral"]
    signals: list[str] = field(default_factory=list)


def calculate_sentiment_score(stock: Stock) -> SentimentResult:
    """Calculate sentiment score based on analyst ratings, short interest, and insider activity.

    Args:
        stock: Stock object with analyst ratings and ownership data

    Returns:
        SentimentResult with concentration score, position, and explanatory signals
    """
    signals: list[str] = []

    # Calculate analyst consensus
    total_analysts = stock.analyst_buy + stock.analyst_hold + stock.analyst_sell
    buy_pct = 0.0
    sell_pct = 0.0

    if total_analysts > 0:
        buy_pct = stock.analyst_buy / total_analysts
        sell_pct = stock.analyst_sell / total_analysts

        # Add analyst signal
        if buy_pct >= 0.9:
            signals.append(
                f"{buy_pct*100:.0f}% analyst buy ratings (extreme bullish consensus)"
            )
        elif buy_pct >= 0.8:
            signals.append(
                f"{buy_pct*100:.0f}% analyst buy ratings (strong bullish consensus)"
            )
        elif sell_pct >= 0.4:
            signals.append(
                f"{sell_pct*100:.0f}% analyst sell ratings (bearish consensus)"
            )

    # Check short interest
    short_interest = stock.short_interest_pct or 0.0
    if short_interest >= 0.20:
        signals.append(
            f"Short interest at {short_interest*100:.0f}% of float (extremely shorted)"
        )
    elif short_interest >= 0.15:
        signals.append(
            f"Short interest at {short_interest*100:.0f}% of float (heavily shorted)"
        )
    elif short_interest >= 0.10:
        signals.append(
            f"Short interest at {short_interest*100:.0f}% of float (elevated)"
        )

    # Check insider activity
    if stock.insider_buys > 0 or stock.insider_sells > 0:
        if stock.insider_sells > stock.insider_buys and stock.insider_buys > 0:
            ratio = stock.insider_sells / stock.insider_buys
            if ratio >= 3:
                signals.append(
                    f"Insider selling outpaces buying {ratio:.0f}:1"
                )
        elif stock.insider_sells > 0 and stock.insider_buys == 0:
            signals.append(
                f"Insider selling with no insider buying ({stock.insider_sells} sells)"
            )
        elif stock.insider_buys > stock.insider_sells and stock.insider_sells > 0:
            ratio = stock.insider_buys / stock.insider_sells
            if ratio >= 3:
                signals.append(
                    f"Insider buying outpaces selling {ratio:.0f}:1 (bullish signal)"
                )
        elif stock.insider_buys > 0 and stock.insider_sells == 0:
            signals.append(
                f"Insider buying with no selling ({stock.insider_buys} buys)"
            )

    # Check institutional ownership concentration
    inst_own = stock.institutional_ownership_pct or 0.0
    if inst_own >= 0.95:
        signals.append(
            f"Institutional ownership at {inst_own*100:.0f}% (extremely concentrated)"
        )
    elif inst_own >= 0.90:
        signals.append(
            f"Institutional ownership at {inst_own*100:.0f}% (highly concentrated)"
        )

    # Determine position and concentration score
    position: Literal["crowded_long", "crowded_short", "neutral"] = "neutral"
    concentration_score = 0.0

    # Check for crowded short first (contrarian opportunity)
    if sell_pct >= 0.40 or short_interest >= 0.15:
        position = "crowded_short"
        # Score based on how extreme the short positioning is
        short_score = min(100, (short_interest / 0.30) * 100)  # 30% = max score
        sell_score = min(100, ((sell_pct - 0.40) / 0.40) * 100) if sell_pct >= 0.40 else 0
        concentration_score = max(short_score, sell_score)

    # Check for crowded long
    elif buy_pct >= 0.80:
        position = "crowded_long"
        # Score based on how extreme the bullish consensus is (80-100% → 0-100)
        concentration_score = min(100, ((buy_pct - 0.80) / 0.20) * 100)

    return SentimentResult(
        concentration_score=concentration_score,
        position=position,
        signals=signals,
    )


class SentimentAnalyzer:
    """Analyze and aggregate sentiment from multiple sources."""

    def analyze(self, data: SentimentData) -> dict:
        """Analyze sentiment data and return insights."""
        result = {
            "ticker": data.ticker,
            "composite_score": data.composite_score,
            "is_bearish": False,
            "sentiment_level": "neutral",
        }

        if data.composite_score is not None:
            if data.composite_score < -0.3:
                result["is_bearish"] = True
                result["sentiment_level"] = "very_bearish"
            elif data.composite_score < 0:
                result["is_bearish"] = True
                result["sentiment_level"] = "bearish"
            elif data.composite_score > 0.3:
                result["sentiment_level"] = "very_bullish"
            elif data.composite_score > 0:
                result["sentiment_level"] = "bullish"

        return result
