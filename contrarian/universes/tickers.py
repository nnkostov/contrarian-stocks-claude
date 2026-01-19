"""Ticker universe definitions with caching."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path

import httpx
import pandas as pd

from contrarian.config import DATA_DIR

logger = logging.getLogger(__name__)

# Cache settings
CACHE_DIR = DATA_DIR / "universes"
CACHE_TTL_DAYS = 7

# Wikipedia URLs
SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
NASDAQ100_URL = "https://en.wikipedia.org/wiki/Nasdaq-100"

# Headers for Wikipedia requests
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def _get_cache_path(name: str) -> Path:
    """Get cache file path for a universe."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"{name}.json"


def _load_cache(name: str) -> list[str] | None:
    """Load cached tickers if not expired."""
    cache_path = _get_cache_path(name)

    if not cache_path.exists():
        return None

    try:
        data = json.loads(cache_path.read_text())
        fetched_at = datetime.fromisoformat(data["fetched_at"])
        if datetime.now() - fetched_at < timedelta(days=CACHE_TTL_DAYS):
            logger.debug(f"Cache hit for {name} universe")
            return data["tickers"]
        logger.debug(f"Cache expired for {name} universe")
    except (json.JSONDecodeError, KeyError):
        logger.warning(f"Invalid cache for {name} universe")

    return None


def _save_cache(name: str, tickers: list[str]) -> None:
    """Save tickers to cache."""
    cache_path = _get_cache_path(name)
    data = {
        "tickers": tickers,
        "fetched_at": datetime.now().isoformat(),
    }
    cache_path.write_text(json.dumps(data, indent=2))
    logger.debug(f"Cached {len(tickers)} tickers for {name} universe")


def get_sp500() -> list[str]:
    """Fetch S&P 500 constituents from Wikipedia.

    Returns:
        List of ~500 ticker symbols
    """
    cached = _load_cache("sp500")
    if cached:
        return cached

    logger.info("Fetching S&P 500 constituents from Wikipedia...")

    try:
        response = httpx.get(SP500_URL, headers=HEADERS, timeout=30.0)
        response.raise_for_status()

        # Parse HTML tables
        tables = pd.read_html(StringIO(response.text))
        # First table contains the constituents
        df = tables[0]

        # Symbol column might be named "Symbol" or "Ticker"
        symbol_col = "Symbol" if "Symbol" in df.columns else "Ticker"
        tickers = df[symbol_col].tolist()

        # Clean up tickers (remove class shares like BRK.B -> BRK-B)
        tickers = [t.replace(".", "-") for t in tickers]

        _save_cache("sp500", tickers)
        logger.info(f"Fetched {len(tickers)} S&P 500 tickers")
        return tickers

    except Exception as e:
        logger.error(f"Failed to fetch S&P 500: {e}")
        # Return fallback sample
        return _get_fallback_sp500()


def get_nasdaq100() -> list[str]:
    """Fetch NASDAQ 100 constituents from Wikipedia.

    Returns:
        List of ~100 ticker symbols
    """
    cached = _load_cache("nasdaq100")
    if cached:
        return cached

    logger.info("Fetching NASDAQ 100 constituents from Wikipedia...")

    try:
        response = httpx.get(NASDAQ100_URL, headers=HEADERS, timeout=30.0)
        response.raise_for_status()

        # Parse HTML tables
        tables = pd.read_html(StringIO(response.text))
        # Find table with Ticker column
        df = None
        for table in tables:
            if "Ticker" in table.columns:
                df = table
                break
            if "Symbol" in table.columns:
                df = table
                break

        if df is None:
            raise ValueError("Could not find ticker table")

        symbol_col = "Ticker" if "Ticker" in df.columns else "Symbol"
        tickers = df[symbol_col].tolist()

        _save_cache("nasdaq100", tickers)
        logger.info(f"Fetched {len(tickers)} NASDAQ 100 tickers")
        return tickers

    except Exception as e:
        logger.error(f"Failed to fetch NASDAQ 100: {e}")
        # Return fallback
        return _get_fallback_nasdaq100()


def get_russell2000() -> list[str]:
    """Fetch Russell 2000 top 500 by market cap.

    Uses a curated list of liquid small-cap stocks since Russell 2000
    doesn't have a readily available public constituent list.

    Returns:
        List of ~500 small-cap ticker symbols
    """
    cached = _load_cache("russell2000")
    if cached:
        return cached

    logger.info("Fetching Russell 2000 top holdings...")

    # Russell 2000 constituents aren't publicly available on Wikipedia
    # Use a curated list of liquid small caps commonly in the index
    # This is a static list that represents typical Russell 2000 constituents
    tickers = _get_russell2000_curated()

    _save_cache("russell2000", tickers)
    logger.info(f"Loaded {len(tickers)} Russell 2000 tickers")
    return tickers


def get_universe(name: str) -> list[str]:
    """Get ticker universe by name.

    Args:
        name: One of 'sp500', 'nasdaq100', 'russell2000', 'all', 'sample'

    Returns:
        List of ticker symbols

    Raises:
        ValueError: If universe name is unknown
    """
    universes = {
        "sp500": get_sp500,
        "nasdaq100": get_nasdaq100,
        "russell2000": get_russell2000,
        "sample": lambda: get_sp500()[:25],  # Quick sample for testing
    }

    name = name.lower()

    if name == "all":
        # Combine all universes, removing duplicates
        all_tickers = set()
        all_tickers.update(get_sp500())
        all_tickers.update(get_nasdaq100())
        all_tickers.update(get_russell2000())
        return sorted(all_tickers)

    if name not in universes:
        available = list(universes.keys()) + ["all"]
        raise ValueError(f"Unknown universe: {name}. Available: {available}")

    return universes[name]()


def _get_fallback_sp500() -> list[str]:
    """Fallback S&P 500 sample if fetch fails."""
    return [
        "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "BRK-B", "UNH", "JNJ",
        "JPM", "V", "PG", "XOM", "HD", "MA", "CVX", "MRK", "ABBV", "PEP",
        "KO", "COST", "AVGO", "LLY", "WMT", "BAC", "PFE", "TMO", "CSCO", "ACN",
        "MCD", "CRM", "DHR", "ABT", "NFLX", "AMD", "NKE", "DIS", "ORCL", "ADBE",
        "TXN", "VZ", "CMCSA", "PM", "NEE", "RTX", "INTC", "HON", "WFC", "UPS",
    ]


def _get_fallback_nasdaq100() -> list[str]:
    """Fallback NASDAQ 100 sample if fetch fails."""
    return [
        "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "NVDA", "META", "TSLA", "AVGO", "COST",
        "PEP", "CSCO", "ADBE", "NFLX", "AMD", "CMCSA", "INTC", "INTU", "QCOM", "TXN",
        "TMUS", "AMGN", "AMAT", "ISRG", "HON", "BKNG", "SBUX", "VRTX", "GILD", "ADP",
        "MDLZ", "LRCX", "REGN", "ADI", "PANW", "MU", "KLAC", "SNPS", "CDNS", "PYPL",
    ]


def _get_russell2000_curated() -> list[str]:
    """Curated list of liquid Russell 2000 small-cap stocks."""
    # Top ~500 most liquid small caps typically found in Russell 2000
    return [
        # Healthcare
        "HALO", "RXRX", "RVMD", "KRYS", "CRNX", "TGTX", "VERA", "ACLX", "ARVN", "IMVT",
        "PCVX", "BCYC", "NUVB", "VCEL", "DNLI", "KYMR", "RLAY", "PRTA", "DVAX", "TARS",
        # Technology
        "CWAN", "FRSH", "BRZE", "GTLB", "ESTC", "CFLT", "MQ", "DOCN", "SUMO", "FROG",
        "API", "ALKT", "AGYS", "NCNO", "SPSC", "AVPT", "DV", "INTA", "PRGS", "PEGA",
        # Financials
        "CUBI", "PPBI", "BANF", "WAFD", "HOMB", "FFIN", "SBCF", "UMBF", "UBSI", "FULT",
        "WSFS", "HOPE", "IBOC", "TCBI", "CVBF", "GBCI", "STBA", "BANR", "TOWN", "HAFC",
        # Industrials
        "AIMC", "MATX", "GMS", "ATKR", "SITE", "SPXC", "ESAB", "EPAC", "DY", "ROAD",
        "IESC", "OSIS", "KFRC", "EXPO", "HLIO", "VICR", "APOG", "ARCB", "WERN", "HTLD",
        # Consumer
        "BOOT", "PLBY", "CHEF", "SHAK", "BJRI", "PLAY", "RUTH", "TXRH", "CAKE", "DENN",
        "BLMN", "JACK", "WING", "PTLO", "LOCO", "BROS", "SBUX", "DIN", "CHUY", "RRGB",
        # Energy
        "MTDR", "PDCE", "SM", "CIVI", "CPE", "CHRD", "VTLE", "GPOR", "ESTE", "SBOW",
        "REI", "NEXT", "PUMP", "PTEN", "LBRT", "RES", "WHD", "OII", "CLB", "WTTR",
        # Real Estate
        "GOOD", "STAG", "TRNO", "REXR", "EGP", "FR", "PLYM", "IIPR", "COLD", "PLD",
        "CUBE", "EXR", "LSI", "NSA", "REXR", "SBRA", "OHI", "MPW", "PEAK", "VTR",
        # Materials
        "KALU", "CRS", "HAYN", "MTRN", "ZEUS", "STLD", "RS", "CMC", "CENX", "AA",
        "ATI", "CLF", "X", "NUE", "SCHN", "TMST", "USAP", "RYAM", "MERC", "SXC",
        # More Tech
        "SMAR", "APPF", "TENB", "VRNS", "CYBR", "SAIL", "PING", "RPD", "NSIT", "EVTC",
        "TASK", "QTWO", "SITM", "CALX", "VIAV", "COMM", "INFN", "LITE", "COHU", "ONTO",
        # More Healthcare
        "RGEN", "BIO", "TECH", "HOLX", "NTRA", "EXAS", "GH", "NVTA", "PACB", "TWIST",
        "CDNA", "CERS", "PRCT", "SILK", "SHOO", "INMD", "ATEC", "GMED", "NUVA", "OFIX",
        # More Financials
        "HBAN", "ZION", "FNB", "SNV", "VLY", "CFR", "BOKF", "CBSH", "PNFP", "WAL",
        "BKU", "CADE", "WTFC", "PACW", "OZK", "ABCB", "SFBS", "FFBC", "NBTB", "TBBK",
        # Consumer Discretionary
        "GOOS", "HELE", "SIG", "WSM", "RH", "ETSY", "W", "CHWY", "CVNA", "KMX",
        "AN", "ABG", "PAG", "SAH", "LAD", "RUSHA", "GPI", "CARS", "VRM", "SFT",
        # More Industrials
        "GVA", "PRIM", "MTZ", "EME", "FIX", "MYRG", "TPC", "AGX", "PWR", "STRL",
        "TNET", "NSP", "BLD", "ROCK", "IBP", "BLDR", "TMHC", "CCS", "KBH", "MDC",
        # Utilities & Infrastructure
        "NOVA", "RUN", "ENPH", "SEDG", "ARRY", "SHLS", "STEM", "BLDP", "PLUG", "FCEL",
        "BE", "CHPT", "EVGO", "BLNK", "DCFC", "NRGV", "PTRA", "LEV", "FSR", "LCID",
        # Biotech
        "IONS", "SRPT", "ALNY", "NBIX", "UTHR", "RARE", "FOLD", "BMRN", "BLUE", "SAGE",
        "ACAD", "PTCT", "CPRX", "SUPN", "ITCI", "AXSM", "INCY", "IRWD", "HZNP", "JAZZ",
        # Software
        "DDOG", "ZS", "CRWD", "NET", "OKTA", "MDB", "SNOW", "PATH", "S", "MNDY",
        "TOST", "BILL", "PCOR", "AZPN", "BSY", "PTC", "ANSS", "CDNS", "SNPS", "MANH",
    ]
