"""Sector data and median valuations."""

# Approximate sector median valuations (updated periodically)
# Source: S&P 500 sector data
SECTOR_MEDIANS: dict[str, dict[str, float]] = {
    "Technology": {"pe": 28.0, "pb": 6.5},
    "Communication Services": {"pe": 18.0, "pb": 2.5},
    "Consumer Cyclical": {"pe": 20.0, "pb": 4.0},
    "Consumer Defensive": {"pe": 22.0, "pb": 5.0},
    "Energy": {"pe": 12.0, "pb": 1.8},
    "Financial Services": {"pe": 14.0, "pb": 1.5},
    "Healthcare": {"pe": 22.0, "pb": 4.5},
    "Industrials": {"pe": 22.0, "pb": 4.0},
    "Basic Materials": {"pe": 15.0, "pb": 2.0},
    "Real Estate": {"pe": 35.0, "pb": 2.5},
    "Utilities": {"pe": 18.0, "pb": 1.8},
}


def get_sector_medians(sector: str | None) -> dict[str, float] | None:
    """Get median P/E and P/B for a sector.

    Args:
        sector: Sector name from yfinance (e.g., 'Technology', 'Healthcare')

    Returns:
        Dict with 'pe' and 'pb' medians, or None if sector not found
    """
    if not sector:
        return None
    return SECTOR_MEDIANS.get(sector)


def calculate_vs_sector(value: float | None, sector: str | None, metric: str) -> float | None:
    """Calculate percentage difference from sector median.

    Args:
        value: Stock's metric value (e.g., P/E ratio)
        sector: Sector name
        metric: 'pe' or 'pb'

    Returns:
        Percentage difference (negative = discount, positive = premium)
    """
    if value is None or not sector:
        return None

    medians = get_sector_medians(sector)
    if not medians:
        return None

    sector_median = medians.get(metric)
    if not sector_median:
        return None

    return ((value - sector_median) / sector_median) * 100
