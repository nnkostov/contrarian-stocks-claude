"""Contrarian Screener CLI."""

import json
import time
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn, TimeElapsedColumn
from rich.table import Table
from rich.text import Text

from contrarian import __version__

app = typer.Typer(
    name="contrarian",
    help="Find oversold stocks with negative sentiment for contrarian investing.",
    add_completion=False,
)
console = Console()


def version_callback(value: bool) -> None:
    """Print version and exit."""
    if value:
        console.print(f"contrarian-screener v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        None,
        "--version",
        "-v",
        help="Show version and exit.",
        callback=version_callback,
        is_eager=True,
    ),
) -> None:
    """
    Contrarian Screener - Find oversold stocks with negative sentiment.

    This tool identifies potential contrarian investment opportunities by:

    - Scanning for stocks with bearish sentiment on StockTwits
    - Analyzing fundamental value indicators (P/E, P/B, etc.)
    - Detecting technically oversold conditions (RSI, 52-week lows)
    - Scoring and ranking stocks by contrarian potential

    Use 'contrarian scan' to run a full analysis, or 'contrarian --help'
    for a list of all available commands.
    """
    pass


@app.command()
def scan(
    universe: str = typer.Option(
        "sample",
        "--universe",
        "-u",
        help="Stock universe to scan (sample, sp500).",
    ),
    top: int = typer.Option(
        10,
        "--top",
        "-n",
        help="Number of top results to show.",
    ),
) -> None:
    """Scan stocks and display contrarian opportunities."""
    console.print(f"[bold]Scanning {universe} universe...[/bold]")
    console.print(f"[dim]This feature is under development.[/dim]")


@app.command()
def watch(
    ticker: str = typer.Argument(..., help="Stock ticker to watch."),
) -> None:
    """Add a stock to your watchlist."""
    console.print(f"[bold]Added {ticker} to watchlist.[/bold]")


@app.command()
def digest() -> None:
    """Generate a daily digest of contrarian picks."""
    console.print("[bold]Generating daily digest...[/bold]")
    console.print("[dim]This feature is under development.[/dim]")


@app.command(name="screen")
def screen_cmd(
    universe: str = typer.Option(
        ..., "--universe", "-u", help="Universe to screen (sp500, nasdaq100, russell2000, sample) or path to ticker file"
    ),
    min_score: float = typer.Option(0, "--min-score", "-s", help="Minimum contrarian score to include"),
    limit: int = typer.Option(20, "--limit", "-n", help="Max results to show"),
    output_format: str = typer.Option("terminal", "--format", "-f", help="Output format: terminal, json, csv, md"),
) -> None:
    """Screen a stock universe for contrarian opportunities."""
    from contrarian.analysis.scoring import ContrarianResult, screen_universe
    from contrarian.data import fetch_stock
    from contrarian.universes import get_universe

    # Load tickers
    tickers = _load_tickers(universe)
    if not tickers:
        console.print(f"[red]Error: No tickers found for universe '{universe}'[/red]")
        raise typer.Exit(1)

    console.print(f"[bold]Screening {len(tickers)} stocks from {universe}...[/bold]")
    console.print()

    # Screen with progress bar
    start_time = time.time()
    results: list[ContrarianResult] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task(f"Screening {universe}...", total=len(tickers))

        def update_progress(ticker: str, completed: int, total: int) -> None:
            progress.update(task, completed=completed, description=f"Screening {ticker}...")

        results = screen_universe(
            tickers,
            min_score=min_score,
            max_workers=5,
            progress_callback=update_progress,
        )

    elapsed = time.time() - start_time

    # Apply limit
    display_results = results[:limit]

    # Fetch stock data for display (need price and other metrics)
    stocks_data = {}
    if output_format == "terminal" and display_results:
        with console.status("[bold]Fetching display data...[/bold]"):
            for r in display_results:
                try:
                    stocks_data[r.ticker] = fetch_stock(r.ticker)
                except Exception:
                    pass

    # Output results
    if output_format == "terminal":
        _print_screen_table(display_results, stocks_data)
    elif output_format == "json":
        _print_screen_json(display_results)
    elif output_format == "csv":
        _print_screen_csv(display_results)
    elif output_format == "md":
        _print_screen_markdown(display_results)
    else:
        console.print(f"[red]Unknown format: {output_format}[/red]")
        raise typer.Exit(1)

    # Summary
    elapsed_str = _format_duration(elapsed)
    console.print()
    console.print(
        f"[dim]Screened {len(tickers)} stocks in {elapsed_str}. "
        f"Found {len(results)} with score >= {min_score}.[/dim]"
    )


def _load_tickers(universe: str) -> list[str]:
    """Load tickers from universe name or file path."""
    from contrarian.universes import get_universe

    # Check if it's a file path
    path = Path(universe)
    if path.exists() and path.is_file():
        tickers = []
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                tickers.append(line.upper())
        return tickers

    # Otherwise treat as universe name
    try:
        return get_universe(universe)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        return []


def _print_screen_table(results, stocks_data: dict) -> None:
    """Print results as Rich table."""
    if not results:
        console.print("[dim]No results found.[/dim]")
        return

    table = Table(title="Contrarian Screening Results")
    table.add_column("Ticker", style="bold")
    table.add_column("Price", justify="right")
    table.add_column("Score", justify="right")
    table.add_column("Position")
    table.add_column("Short%", justify="right")
    table.add_column("Analyst")
    table.add_column("Signal")

    signal_colors = {
        "CONTRARIAN_LONG": "green",
        "CONTRARIAN_SHORT": "red",
        "WATCH": "yellow",
        "NEUTRAL": "dim",
    }

    for r in results:
        stock = stocks_data.get(r.ticker)
        price = f"${stock.price:.2f}" if stock else "N/A"
        short_pct = f"{stock.short_interest_pct * 100:.0f}%" if stock and stock.short_interest_pct else "N/A"
        analyst = f"{stock.analyst_buy}B/{stock.analyst_hold}H/{stock.analyst_sell}S" if stock else "N/A"

        signal_color = signal_colors.get(r.signal, "white")

        table.add_row(
            r.ticker,
            price,
            f"{r.contrarian_score:.1f}",
            r.sentiment.position,
            short_pct,
            analyst,
            Text(r.signal, style=signal_color),
        )

    console.print(table)


def _print_screen_json(results) -> None:
    """Print results as JSON."""
    data = [
        {
            "ticker": r.ticker,
            "contrarian_score": r.contrarian_score,
            "position": r.sentiment.position,
            "signal": r.signal,
            "summary": r.summary,
        }
        for r in results
    ]
    console.print(json.dumps(data, indent=2))


def _print_screen_csv(results) -> None:
    """Print results as CSV."""
    print("ticker,contrarian_score,position,signal,summary")
    for r in results:
        # Escape quotes in summary
        summary = r.summary.replace('"', '""')
        print(f'{r.ticker},{r.contrarian_score:.1f},{r.sentiment.position},{r.signal},"{summary}"')


def _print_screen_markdown(results) -> None:
    """Print results as Markdown table."""
    print("| Ticker | Score | Position | Signal | Summary |")
    print("|--------|-------|----------|--------|---------|")
    for r in results:
        print(f"| {r.ticker} | {r.contrarian_score:.1f} | {r.sentiment.position} | {r.signal} | {r.summary} |")


def _format_duration(seconds: float) -> str:
    """Format seconds as human-readable duration."""
    if seconds < 60:
        return f"{seconds:.0f}s"
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes}m {secs}s"


@app.command()
def analyze(
    ticker: str = typer.Argument(..., help="Stock ticker to analyze."),
    deep: bool = typer.Option(
        False, "--deep", "-d", help="Show detailed analysis with all metrics and price chart."
    ),
    with_news: bool = typer.Option(
        False, "--with-news", "-n", help="Include AI-powered news sentiment analysis (requires ANTHROPIC_API_KEY)."
    ),
) -> None:
    """Analyze a single stock for contrarian opportunities."""
    from dataclasses import replace

    from contrarian.analysis.scoring import calculate_contrarian_score
    from contrarian.data import InvalidTickerError, fetch_stock

    ticker = ticker.upper()

    try:
        with console.status(f"[bold]Fetching data for {ticker}...[/bold]"):
            stock = fetch_stock(ticker)
            result = calculate_contrarian_score(stock)
    except InvalidTickerError:
        console.print(f"[red]Error: Invalid ticker '{ticker}'[/red]")
        raise typer.Exit(1)

    # Fetch news sentiment if requested (Quick Win 4)
    if with_news:
        with console.status(f"[bold]Analyzing news sentiment for {ticker}...[/bold]"):
            from contrarian.analysis.llm_sentiment import analyze_news_sentiment
            from contrarian.data.news import NewsFetcher

            news_fetcher = NewsFetcher()
            headlines = news_fetcher.get_headlines(ticker)

            if headlines:
                headline_texts = [h.title for h in headlines]
                sentiment = analyze_news_sentiment(ticker, headline_texts)

                if sentiment:
                    stock = replace(
                        stock,
                        news_sentiment=sentiment.sentiment,
                        news_narrative=sentiment.narrative,
                    )

    # Calculate 52-week range position
    range_pct = 0
    pct_from_high = 0
    if stock.fifty_two_week_high > stock.fifty_two_week_low:
        range_pct = int(
            (stock.price - stock.fifty_two_week_low)
            / (stock.fifty_two_week_high - stock.fifty_two_week_low)
            * 100
        )
        pct_from_high = ((stock.price - stock.fifty_two_week_high) / stock.fifty_two_week_high) * 100

    # Header
    console.print()
    console.print(Panel(f"[bold]{ticker} Analysis[/bold]", style="blue"))

    # Price Context Section (Quick Win 5)
    _print_price_context(stock, range_pct, pct_from_high)

    # Earnings Warning (Quick Win 2)
    _print_earnings_warning(stock)

    # Scores box
    _print_scores_box(result)

    # IV Percentile (Quick Win 1)
    _print_iv_percentile(stock)

    # Summary
    console.print(f"  [bold]Summary:[/bold] {result.summary}")
    console.print()

    # News Sentiment (Quick Win 4)
    _print_news_sentiment(stock)

    # Deep analysis
    if deep:
        _print_deep_analysis(stock, result)


def _print_price_context(stock, range_pct: int, pct_from_high: float) -> None:
    """Print price context section (Quick Win 5)."""
    # Price with change from high
    change_str = f"▼ {abs(pct_from_high):.0f}%" if pct_from_high < 0 else f"▲ {pct_from_high:.0f}%"
    console.print(
        f"  [bold]Price:[/bold] ${stock.price:.2f} ({change_str} from 52-week high)"
    )

    # 52-week range bar
    bar_width = 20
    filled = int(range_pct / 100 * bar_width)
    bar = "█" * filled + "░" * (bar_width - filled)
    console.print(
        f"  [dim]52W Range:[/dim] ${stock.fifty_two_week_low:.2f} |{bar}| ${stock.fifty_two_week_high:.2f}"
    )

    # Performance line
    perf_parts = []
    if stock.price_change_1m is not None:
        color = "green" if stock.price_change_1m >= 0 else "red"
        perf_parts.append(f"[{color}]1M: {stock.price_change_1m:+.0f}%[/{color}]")
    if stock.price_change_3m is not None:
        color = "green" if stock.price_change_3m >= 0 else "red"
        perf_parts.append(f"[{color}]3M: {stock.price_change_3m:+.0f}%[/{color}]")
    if stock.price_change_6m is not None:
        color = "green" if stock.price_change_6m >= 0 else "red"
        perf_parts.append(f"[{color}]6M: {stock.price_change_6m:+.0f}%[/{color}]")
    if stock.price_change_1y is not None:
        color = "green" if stock.price_change_1y >= 0 else "red"
        perf_parts.append(f"[{color}]1Y: {stock.price_change_1y:+.0f}%[/{color}]")

    if perf_parts:
        console.print(f"  [dim]Performance:[/dim] " + " | ".join(perf_parts))

    console.print()


def _print_earnings_warning(stock) -> None:
    """Print earnings proximity warning (Quick Win 2)."""
    if stock.days_to_earnings is None:
        return

    days = stock.days_to_earnings
    date_str = stock.next_earnings_date.strftime("%b %d") if stock.next_earnings_date else ""

    if days <= 7:
        console.print(f"  [bold red]⚠️ EARNINGS IN {days} DAYS ({date_str}) - High event risk[/bold red]")
    elif days <= 14:
        console.print(f"  [yellow]📅 Earnings in {days} days ({date_str})[/yellow]")
    elif days <= 30:
        console.print(f"  [dim]📅 Earnings: {date_str} ({days} days)[/dim]")

    console.print()


def _print_iv_percentile(stock) -> None:
    """Print IV percentile display (Quick Win 1)."""
    if stock.current_iv is None:
        return

    # IV percentile bar
    iv_pct = stock.iv_percentile or 0
    bar_width = 10
    filled = int(iv_pct / 100 * bar_width)
    bar = "█" * filled + "░" * (bar_width - filled)

    # Determine label based on percentile
    if iv_pct >= 70:
        label = "[red](elevated fear)[/red]"
    elif iv_pct >= 50:
        label = "[yellow](moderate)[/yellow]"
    elif iv_pct >= 30:
        label = "[dim](low)[/dim]"
    else:
        label = "[green](complacency)[/green]"

    console.print(f"  [bold]IV Percentile:[/bold] {bar} {iv_pct}% {label}")
    console.print()


def _print_news_sentiment(stock) -> None:
    """Print news sentiment (Quick Win 4)."""
    if stock.news_sentiment is None:
        return

    # Determine sentiment color and emoji
    sentiment_styles = {
        "bullish": ("green", "📈"),
        "bearish": ("red", "📉"),
        "neutral": ("dim", "📊"),
        "mixed": ("yellow", "📰"),
    }
    color, emoji = sentiment_styles.get(stock.news_sentiment, ("white", "📰"))

    narrative = stock.news_narrative or "No narrative available"
    console.print(
        f"  {emoji} [bold]News:[/bold] [{color}]{stock.news_sentiment.capitalize()}[/{color}] - \"{narrative}\""
    )
    console.print()


def _print_scores_box(result) -> None:
    """Print the scores in a formatted box."""
    # Determine signal color
    signal_colors = {
        "CONTRARIAN_LONG": "green",
        "CONTRARIAN_SHORT": "red",
        "WATCH": "yellow",
        "NEUTRAL": "dim",
    }
    signal_color = signal_colors.get(result.signal, "white")

    # Position color
    position_colors = {
        "crowded_long": "red",
        "crowded_short": "green",
        "neutral": "dim",
    }
    position_color = position_colors.get(result.sentiment.position, "white")

    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Label", style="bold")
    table.add_column("Score", justify="right")
    table.add_column("Extra")

    table.add_row(
        "Sentiment:",
        f"{result.sentiment.concentration_score:.1f}",
        Text(result.sentiment.position, style=position_color),
    )
    table.add_row(
        "Fundamentals:",
        f"{result.fundamentals.divergence_score:.1f}",
        "",
    )
    table.add_row(
        "Combined:",
        f"{result.contrarian_score:.1f}",
        Text(result.signal, style=f"bold {signal_color}"),
    )

    console.print(Panel(table, padding=(0, 1)))


def _print_sector_comparison(stock) -> None:
    """Print sector valuation comparison (Quick Win 6)."""
    if not stock.sector:
        return

    from contrarian.universes.sectors import get_sector_medians

    medians = get_sector_medians(stock.sector)
    if not medians:
        return

    console.print(f"  [bold blue]Valuation vs. Sector ({stock.sector})[/bold blue]")
    console.print("  " + "─" * 50)

    # P/E comparison
    if stock.pe_ratio and stock.pe_vs_sector is not None:
        discount_label = "discount" if stock.pe_vs_sector < 0 else "premium"
        color = "green" if stock.pe_vs_sector < 0 else "red"
        console.print(
            f"  P/E:  {stock.pe_ratio:.1f} (sector: {medians['pe']:.1f}) → "
            f"[{color}]{abs(stock.pe_vs_sector):.0f}% {discount_label}[/{color}]"
        )

    # P/B comparison
    if stock.pb_ratio and stock.pb_vs_sector is not None:
        discount_label = "discount" if stock.pb_vs_sector < 0 else "premium"
        color = "green" if stock.pb_vs_sector < 0 else "red"
        console.print(
            f"  P/B:  {stock.pb_ratio:.1f} (sector: {medians['pb']:.1f}) → "
            f"[{color}]{abs(stock.pb_vs_sector):.0f}% {discount_label}[/{color}]"
        )

    console.print()


def _print_top_holders(stock) -> None:
    """Print top institutional holders table (Quick Win 3)."""
    if not stock.top_holders:
        return

    console.print("  [bold blue]Top Institutional Holders[/bold blue]")
    console.print("  " + "─" * 50)

    holders_table = Table(show_header=True, box=None, padding=(0, 1))
    holders_table.add_column("Institution", style="dim")
    holders_table.add_column("Shares", justify="right")
    holders_table.add_column("% Held", justify="right")
    holders_table.add_column("Change", justify="right")

    for holder in stock.top_holders[:5]:
        # Format shares
        if holder.shares >= 1_000_000_000:
            shares_str = f"{holder.shares / 1_000_000_000:.1f}B"
        elif holder.shares >= 1_000_000:
            shares_str = f"{holder.shares / 1_000_000:.1f}M"
        else:
            shares_str = f"{holder.shares:,}"

        # Format change
        if holder.change_pct is not None:
            if holder.change_pct == 0:
                change_str = "—"
            else:
                color = "green" if holder.change_pct > 0 else "red"
                change_str = f"[{color}]{holder.change_pct:+.1f}%[/{color}]"
        else:
            change_str = "N/A"

        holders_table.add_row(
            holder.name[:25],
            shares_str,
            f"{holder.pct_held:.2f}%",
            change_str,
        )

    console.print(holders_table)
    console.print()


def _print_deep_analysis(stock, result) -> None:
    """Print detailed metrics, signals, and price chart."""
    # Sector Comparison Section (Quick Win 6)
    _print_sector_comparison(stock)

    # Metrics section
    console.print("  [bold blue]Metrics[/bold blue]")
    console.print("  " + "─" * 50)

    metrics_table = Table(show_header=False, box=None, padding=(0, 1))
    metrics_table.add_column("Label", style="dim")
    metrics_table.add_column("Value", justify="right")

    pe_str = f"{stock.pe_ratio:.2f}" if stock.pe_ratio else "N/A"
    growth_str = f"{stock.revenue_growth * 100:.1f}%" if stock.revenue_growth else "N/A"
    margin_str = f"{stock.profit_margin * 100:.1f}%" if stock.profit_margin else "N/A"
    short_str = f"{stock.short_interest_pct * 100:.1f}%" if stock.short_interest_pct else "N/A"

    metrics_table.add_row("P/E Ratio:", pe_str)
    metrics_table.add_row("Revenue Growth:", growth_str)
    metrics_table.add_row("Profit Margin:", margin_str)
    metrics_table.add_row("Short Interest:", short_str)
    metrics_table.add_row("Insider Buys:", str(stock.insider_buys))
    metrics_table.add_row("Insider Sells:", str(stock.insider_sells))

    console.print(metrics_table)
    console.print()

    # Top Holders Section (Quick Win 3)
    _print_top_holders(stock)

    # Signals section
    all_signals = result.sentiment.signals + result.fundamentals.signals
    if all_signals:
        console.print("  [bold blue]Signals[/bold blue]")
        console.print("  " + "─" * 50)
        for signal in all_signals:
            console.print(f"  [green]•[/green] {signal}")
        console.print()

    # Price chart
    _print_price_chart(stock.ticker)


def _print_price_chart(ticker: str) -> None:
    """Print ASCII price chart using historical data."""
    import yfinance as yf
    from asciichartpy import plot

    console.print("  [bold blue]52-Week Price Chart[/bold blue]")
    console.print("  " + "─" * 50)

    try:
        # Fetch 1 year of daily data
        yf_ticker = yf.Ticker(ticker)
        hist = yf_ticker.history(period="1y")

        if hist.empty:
            console.print("  [dim]No historical data available[/dim]")
            return

        # Downsample to ~60 points for readable chart
        prices = hist["Close"].tolist()
        step = max(1, len(prices) // 60)
        sampled_prices = prices[::step]

        # Generate chart
        chart = plot(sampled_prices, {"height": 10})

        # Indent each line
        for line in chart.split("\n"):
            console.print(f"  {line}")

    except Exception as e:
        console.print(f"  [dim]Could not generate chart: {e}[/dim]")

    console.print()


if __name__ == "__main__":
    app()
