# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Contrarian Stock Screener** - A CLI and web-based tool for identifying contrarian investment opportunities by analyzing divergence between market sentiment and fundamental value. The tool identifies "crowded longs" (potential shorts) and "crowded shorts" (potential longs) by scoring sentiment concentration and fundamental divergence.

### Tech Stack

- **Python**: 3.10+
- **Package Manager**: uv (preferred) or pip
- **CLI Framework**: Typer
- **UI**: Rich (terminal), Streamlit (web)
- **Data Sources**: yfinance, Finviz (scraping), RapidAPI (optional), StockTwits API
- **AI**: Anthropic Claude API (for news sentiment analysis)
- **Caching**: SQLite via sqlite-utils

## Development Commands

### Environment Setup

```bash
# Create virtual environment (if not exists)
python -m venv .venv

# Activate (Windows/WSL)
source .venv/bin/activate

# Install dependencies with uv
uv pip install -e .

# Or with pip
pip install -e .
```

### Running the Application

```bash
# CLI - Analyze single stock
contrarian analyze TSLA

# CLI - Screen universe
contrarian screen --universe sp500 --min-score 70

# Web Interface
contrarian-web
# Then navigate to http://localhost:8501
```

### Common Commands

```bash
# Run basic screen
contrarian screen --universe sample --limit 10

# Deep analysis with all features
contrarian analyze COIN --deep --with-news

# Export formats
contrarian screen --universe nasdaq100 --format json > output.json
contrarian screen --universe sp500 --format csv > output.csv
contrarian screen --universe sp500 --format md > output.md
```

## Project Structure

```
contrarian-stocks-claude/
├── contrarian/                    # Main package
│   ├── cli.py                     # CLI entry point (Typer commands)
│   ├── config.py                  # Configuration and env vars
│   ├── models/
│   │   ├── stock.py               # Stock dataclass with all fields
│   │   └── sentiment.py           # Sentiment data models
│   ├── data/
│   │   ├── yahoo.py               # YahooFinanceClient (RapidAPI + yfinance)
│   │   ├── finviz.py              # FinvizScraper (web scraping)
│   │   ├── stocktwits.py          # StockTwits API
│   │   ├── news.py                # NewsFetcher for headlines
│   │   └── cache.py               # SQLite caching with StockCache
│   ├── analysis/
│   │   ├── sentiment.py           # calculate_sentiment_score()
│   │   ├── fundamentals.py        # calculate_fundamental_score()
│   │   ├── scoring.py             # calculate_contrarian_score() + screen_universe()
│   │   └── llm_sentiment.py       # Claude API news sentiment
│   ├── output/
│   │   ├── terminal.py            # Rich terminal formatting
│   │   ├── export.py              # JSON/CSV/MD export
│   │   └── digest.py              # Daily report generation
│   ├── universes/
│   │   ├── tickers.py             # Universe definitions (sp500, nasdaq100, etc.)
│   │   └── sectors.py             # Sector median calculations
│   └── web/
│       ├── app.py                 # Streamlit app entry point
│       ├── pages/                 # Streamlit pages
│       └── components/            # Reusable UI components
├── data/
│   ├── cache.db                   # SQLite cache (auto-generated)
│   └── universes/                 # CSV files with ticker lists
├── pyproject.toml                 # Dependencies and package config
└── contrarian-screener-*.md       # Design documents and plans
```

## Architecture Overview

### Core Data Flow

1. **Data Fetching** (`contrarian/data/`)
   - `YahooFinanceClient`: Primary data source supporting both free (yfinance library) and paid (RapidAPI) modes
   - `FinvizScraper`: Web scraping for short interest and insider transactions
   - All fetchers use `StockCache` (SQLite) with TTL to avoid rate limits
   - Rate limiting is built into each client based on source

2. **Analysis Pipeline** (`contrarian/analysis/`)
   - `calculate_sentiment_score()`: Analyzes analyst consensus, short interest, insider activity → `SentimentResult` with `position` ("crowded_long", "crowded_short", "neutral")
   - `calculate_fundamental_score()`: Evaluates valuation, growth, margins based on sentiment position → `FundamentalResult` with divergence score
   - `calculate_contrarian_score()`: Combines sentiment (50%) + fundamentals (50%) → `ContrarianResult` with signal ("CONTRARIAN_LONG", "CONTRARIAN_SHORT", "WATCH", "NEUTRAL")

3. **Screening** (`contrarian/analysis/scoring.py`)
   - `screen_universe()`: Parallel processing of ticker lists using ThreadPoolExecutor
   - Handles failures gracefully (invalid tickers, missing data)
   - Returns sorted list of `ContrarianResult` objects

4. **Output** (`contrarian/output/` and `contrarian/cli.py`)
   - Terminal: Rich tables with color-coded signals
   - Export: JSON, CSV, Markdown formats
   - Web: Streamlit dashboard at `contrarian/web/`

### Key Design Patterns

- **Dataclasses**: All models use `@dataclass` for immutability and type safety
- **Graceful Degradation**: Missing data (e.g., short interest, IV) doesn't break analysis
- **Caching Strategy**: SQLite cache with 4-hour TTL to balance freshness and API limits
- **Rate Limiting**: Per-client rate limiting based on free vs. paid API tiers

## API Keys and Configuration

Create a `.env` file in project root:

```bash
# Optional: Yahoo Finance via RapidAPI (higher rate limits)
YAHOO_RAPIDAPI_KEY=your_key_here

# Optional: Finviz Elite API (if subscribed)
FINVIZ_API_KEY=your_key_here

# Optional: Claude API (for news sentiment analysis with --with-news)
ANTHROPIC_API_KEY=sk-ant-...
```

**Without API keys**: Tool works fine with free yfinance and web scraping (slower, more conservative rate limits).

## Scoring Methodology

### Sentiment Concentration Score (0-100)
Measures how "crowded" a position is:
- High analyst buy % → crowded long
- High short interest % → crowded short
- Insider selling → supports crowded long thesis
- Insider buying → supports crowded short thesis

### Fundamental Divergence Score (0-100)
Based on sentiment position:
- **Crowded Long**: Looks for weakness (slowing growth, margin compression, high valuation)
- **Crowded Short**: Looks for strength (stable margins, insider buying, low valuation, improving trends)

### Combined Contrarian Score
`(sentiment_score * 0.5) + (fundamental_score * 0.5)`

Signal thresholds:
- `> 70` + crowded_short → `CONTRARIAN_LONG`
- `> 70` + crowded_long → `CONTRARIAN_SHORT`
- `>= 50` → `WATCH`
- `< 50` → `NEUTRAL`

## Quick Wins Features

The codebase includes "Quick Win" enhancements (see `contrarian-screener-v2-quickwins.md`):

1. **IV Percentile**: Shows options-implied fear/greed via `current_iv` and `iv_percentile` fields
2. **Earnings Proximity**: `days_to_earnings` field warns of binary event risk
3. **Top Institutional Holders**: `top_holders` list shows who owns the stock
4. **News Sentiment**: AI-powered sentiment via `--with-news` flag using Claude API
5. **Price Context**: Multiple timeframe returns (`price_change_1m`, `price_change_3m`, etc.)
6. **Sector Comparison**: `pe_vs_sector` and `pb_vs_sector` fields for relative valuation

## Common Issues and Solutions

### Rate Limiting
- Symptoms: HTTP 429 errors or slow scraping blocks
- Solution: Tool auto-throttles based on API tier. Consider adding API keys for higher limits.
- Cache: SQLite cache at `data/cache.db` with 4-hour TTL reduces API calls

### Invalid Tickers
- `InvalidTickerError` raised when ticker not found
- Screen commands skip invalid tickers and log warnings

### Missing Data Fields
- Optional fields (`short_interest_pct`, `current_iv`, etc.) may be `None`
- Analysis gracefully handles missing data with reduced scores

### Web Scraping Blocks
- Finviz occasionally blocks aggressive scraping
- Solution: Use longer delays or Finviz Elite API key

## Design Documents

- `contrarian-screener-plan.md`: Original detailed design and implementation roadmap
- `contrarian-screener-v2-plan.md`: V2 enhancements (backtesting, advanced features)
- `contrarian-screener-v2-quickwins.md`: Quick enhancement guide for single session improvements

## Development Principles

1. **Fail Gracefully**: Missing data should reduce score, not crash
2. **Cache Aggressively**: Respect rate limits via SQLite cache
3. **Type Everything**: Use type hints and dataclasses throughout
4. **CLI First**: Primary interface is CLI; web is supplementary
5. **No Secrets in Code**: All API keys via environment variables
6. **Meaningful Defaults**: Tool should work out-of-box without configuration

## Testing Notes

Currently no formal test suite. When adding tests:
- Focus on scoring logic (`contrarian/analysis/`)
- Mock external API calls (yahoo, finviz, etc.)
- Test edge cases: missing data, invalid tickers, empty responses
- Integration tests for end-to-end screening workflow
