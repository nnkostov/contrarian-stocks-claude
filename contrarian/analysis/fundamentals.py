"""Fundamental analysis module."""

from dataclasses import dataclass, field
from typing import Literal

from contrarian.models.stock import Stock


@dataclass
class FundamentalResult:
    """Result of fundamental analysis for divergence signals."""

    divergence_score: float  # 0-100, higher = stronger divergence signal
    signals: list[str] = field(default_factory=list)


def calculate_fundamental_score(
    stock: Stock,
    sentiment_position: Literal["crowded_long", "crowded_short", "neutral"],
) -> FundamentalResult:
    """Calculate fundamental divergence score based on sentiment position.

    For crowded_long positions, looks for WARNING signs (fundamentals don't support the bullishness).
    For crowded_short positions, looks for STRENGTH signs (fundamentals contradict the bearishness).

    Args:
        stock: Stock object with fundamental data
        sentiment_position: The sentiment position from calculate_sentiment_score()

    Returns:
        FundamentalResult with divergence score and explanatory signals
    """
    if sentiment_position == "neutral":
        return FundamentalResult(divergence_score=0.0, signals=[])

    signals: list[str] = []
    score = 0.0

    # Calculate 52-week range position
    range_position = 0.5  # default to middle
    if stock.fifty_two_week_high > stock.fifty_two_week_low:
        range_position = (stock.price - stock.fifty_two_week_low) / (
            stock.fifty_two_week_high - stock.fifty_two_week_low
        )

    if sentiment_position == "crowded_long":
        # Look for WARNING signs - fundamentals that don't support the bullish consensus
        score, signals = _analyze_crowded_long(stock, range_position)
    else:  # crowded_short
        # Look for STRENGTH signs - fundamentals that contradict the bearish positioning
        score, signals = _analyze_crowded_short(stock, range_position)

    return FundamentalResult(
        divergence_score=min(100.0, score),
        signals=signals,
    )


def _analyze_crowded_long(stock: Stock, range_position: float) -> tuple[float, list[str]]:
    """Analyze a crowded long position for warning signs."""
    signals: list[str] = []
    score = 0.0

    # High P/E warning
    if stock.pe_ratio is not None:
        if stock.pe_ratio > 50:
            signals.append(f"P/E of {stock.pe_ratio:.1f} suggests significant overvaluation risk")
            score += 30
        elif stock.pe_ratio > 30:
            signals.append(f"P/E of {stock.pe_ratio:.1f} is elevated - valuation risk")
            score += 20

    # Slowing revenue growth warning
    if stock.revenue_growth is not None:
        growth_pct = stock.revenue_growth * 100
        if growth_pct < 5:
            signals.append(f"Revenue growth of {growth_pct:.1f}% is weak - may not justify premium")
            score += 25
        elif growth_pct < 10:
            signals.append(f"Revenue growth of {growth_pct:.1f}% is slowing")
            score += 15

    # Low margin warning
    if stock.profit_margin is not None:
        margin_pct = stock.profit_margin * 100
        if margin_pct < 5:
            signals.append(f"Profit margin of {margin_pct:.1f}% is very thin")
            score += 25
        elif margin_pct < 10:
            signals.append(f"Profit margin of {margin_pct:.1f}% is below average")
            score += 15

    # Insider selling warning
    if stock.insider_sells > stock.insider_buys and stock.insider_buys > 0:
        ratio = stock.insider_sells / stock.insider_buys
        if ratio >= 2:
            signals.append(f"Insiders selling {ratio:.1f}:1 vs buying - potential red flag")
            score += 20
    elif stock.insider_sells > 0 and stock.insider_buys == 0:
        signals.append(f"Insider selling ({stock.insider_sells}) with no buying")
        score += 15

    # Near 52-week high warning
    if range_position > 0.95:
        signals.append(f"Trading at {range_position*100:.0f}% of 52-week range - near all-time high")
        score += 15
    elif range_position > 0.90:
        signals.append(f"Trading at {range_position*100:.0f}% of 52-week range - extended")
        score += 10

    return score, signals


def _analyze_crowded_short(stock: Stock, range_position: float) -> tuple[float, list[str]]:
    """Analyze a crowded short position for strength signs."""
    signals: list[str] = []
    score = 0.0

    # Low P/E strength (but not negative/unprofitable)
    if stock.pe_ratio is not None and stock.pe_ratio > 0:
        if stock.pe_ratio < 12:
            signals.append(f"P/E of {stock.pe_ratio:.1f} suggests potential undervaluation")
            score += 25
        elif stock.pe_ratio < 20:
            signals.append(f"P/E of {stock.pe_ratio:.1f} is reasonable despite bearish sentiment")
            score += 15

    # Strong revenue growth
    if stock.revenue_growth is not None:
        growth_pct = stock.revenue_growth * 100
        if growth_pct > 25:
            signals.append(f"Strong revenue growth of {growth_pct:.1f}% contradicts bearish thesis")
            score += 30
        elif growth_pct > 15:
            signals.append(f"Solid revenue growth of {growth_pct:.1f}%")
            score += 20

    # Healthy margins
    if stock.profit_margin is not None:
        margin_pct = stock.profit_margin * 100
        if margin_pct > 20:
            signals.append(f"Strong profit margin of {margin_pct:.1f}% indicates quality business")
            score += 25
        elif margin_pct > 15:
            signals.append(f"Healthy profit margin of {margin_pct:.1f}%")
            score += 15

    # Insider buying strength
    if stock.insider_buys > stock.insider_sells and stock.insider_sells > 0:
        ratio = stock.insider_buys / stock.insider_sells
        if ratio >= 2:
            signals.append(f"Insider buying outpaces selling {ratio:.1f}:1 - bullish signal")
            score += 25
    elif stock.insider_buys > 0 and stock.insider_sells == 0:
        signals.append(f"Insider buying ({stock.insider_buys}) with no selling - strong conviction")
        score += 20

    # Near 52-week low - potential value
    if range_position < 0.15:
        signals.append(f"Trading at {range_position*100:.0f}% of 52-week range - potential deep value")
        score += 20
    elif range_position < 0.30:
        signals.append(f"Trading at {range_position*100:.0f}% of 52-week range - value territory")
        score += 15

    return score, signals


class FundamentalAnalyzer:
    """Analyze stock fundamentals for value indicators."""

    def analyze(self, stock: Stock) -> dict:
        """Analyze fundamental data and return insights."""
        result = {
            "ticker": stock.ticker,
            "is_undervalued": False,
            "value_signals": [],
            "risk_signals": [],
        }

        # Check P/E ratio
        if stock.pe_ratio is not None and stock.pe_ratio < 15:
            result["value_signals"].append(f"Low P/E: {stock.pe_ratio:.1f}")
            result["is_undervalued"] = True

        # Check price to book
        if stock.pb_ratio is not None and stock.pb_ratio < 1.5:
            result["value_signals"].append(f"Low P/B: {stock.pb_ratio:.2f}")
            result["is_undervalued"] = True

        # Check 52-week position
        if stock.price and stock.fifty_two_week_low and stock.fifty_two_week_high:
            range_position = (stock.price - stock.fifty_two_week_low) / (
                stock.fifty_two_week_high - stock.fifty_two_week_low
            )
            if range_position < 0.3:
                result["value_signals"].append(
                    f"Near 52w low: {range_position:.0%} of range"
                )

        return result
