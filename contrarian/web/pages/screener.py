"""Universe Screener page - bulk screening with filters."""

import pandas as pd
import streamlit as st


def render_screener_page() -> None:
    """Render the universe screener page."""
    st.title("📋 Universe Screener")
    st.markdown("Screen entire stock universes for contrarian opportunities.")

    # Filters
    col1, col2, col3 = st.columns(3)

    with col1:
        universe = st.selectbox(
            "Select Universe",
            ["sample", "sp500", "nasdaq100", "russell2000"],
            format_func=lambda x: {
                "sample": "Sample (10 stocks)",
                "sp500": "S&P 500 (503 stocks)",
                "nasdaq100": "NASDAQ 100 (101 stocks)",
                "russell2000": "Russell 2000 (2000 stocks)",
            }.get(x, x),
        )

    with col2:
        min_score = st.slider("Minimum Score", 0, 100, 0, 5)

    with col3:
        limit = st.number_input("Max Results", 5, 100, 20, 5)

    # Run button
    if st.button("🚀 Run Screener", type="primary", use_container_width=True):
        _run_screener(universe, min_score, limit)

    # Display previous results if available
    elif "screener_results" in st.session_state:
        _display_results(st.session_state["screener_results"])


def _run_screener(universe: str, min_score: float, limit: int) -> None:
    """Run the screener and display results."""
    from contrarian.analysis.scoring import screen_universe
    from contrarian.data import fetch_stock
    from contrarian.universes import get_universe

    # Load tickers
    try:
        tickers = get_universe(universe)
    except ValueError as e:
        st.error(f"❌ Error loading universe: {e}")
        return

    st.info(f"Screening {len(tickers)} stocks from {universe}...")

    # Progress bar
    progress_bar = st.progress(0)
    status_text = st.empty()

    def update_progress(ticker: str, completed: int, total: int) -> None:
        progress = completed / total
        progress_bar.progress(progress)
        status_text.text(f"Analyzing {ticker}... ({completed}/{total})")

    # Run screening
    try:
        results = screen_universe(
            tickers,
            min_score=min_score,
            max_workers=5,
            progress_callback=update_progress,
        )
    except Exception as e:
        st.error(f"❌ Screening failed: {e}")
        return

    # Complete progress
    progress_bar.progress(1.0)
    status_text.text(f"Complete! Found {len(results)} results.")

    # Apply limit
    results = results[:limit]

    # Fetch additional data for display
    stocks_data = {}
    with st.spinner("Fetching display data..."):
        for r in results:
            try:
                stocks_data[r.ticker] = fetch_stock(r.ticker)
            except Exception:
                pass

    # Build results dataframe
    results_data = []
    for r in results:
        stock = stocks_data.get(r.ticker)
        results_data.append(
            {
                "Ticker": r.ticker,
                "Price": f"${stock.price:.2f}" if stock else "N/A",
                "Score": f"{r.contrarian_score:.1f}",
                "Position": r.sentiment.position,
                "Short %": (
                    f"{stock.short_interest_pct * 100:.1f}%"
                    if stock and stock.short_interest_pct
                    else "N/A"
                ),
                "Signal": r.signal,
                "Summary": r.summary,
            }
        )

    # Store in session state
    st.session_state["screener_results"] = results_data
    st.session_state["screener_raw_results"] = results

    _display_results(results_data)


def _display_results(results_data: list[dict]) -> None:
    """Display screening results."""
    if not results_data:
        st.warning("No results found. Try lowering the minimum score.")
        return

    st.markdown("---")
    st.subheader(f"📊 Results ({len(results_data)} stocks)")

    # Create dataframe
    df = pd.DataFrame(results_data)

    # Add color coding for signals
    def style_signal(val):
        colors = {
            "CONTRARIAN_LONG": "background-color: #d4edda; color: #155724;",
            "CONTRARIAN_SHORT": "background-color: #f8d7da; color: #721c24;",
            "WATCH": "background-color: #fff3cd; color: #856404;",
            "NEUTRAL": "background-color: #e2e3e5; color: #383d41;",
        }
        return colors.get(val, "")

    def style_position(val):
        colors = {
            "crowded_short": "background-color: #d4edda; color: #155724;",
            "crowded_long": "background-color: #f8d7da; color: #721c24;",
            "neutral": "background-color: #e2e3e5; color: #383d41;",
        }
        return colors.get(val, "")

    # Display styled dataframe
    styled_df = df.style.applymap(style_signal, subset=["Signal"]).applymap(
        style_position, subset=["Position"]
    )

    st.dataframe(
        styled_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Ticker": st.column_config.TextColumn("Ticker", width="small"),
            "Price": st.column_config.TextColumn("Price", width="small"),
            "Score": st.column_config.TextColumn("Score", width="small"),
            "Position": st.column_config.TextColumn("Position", width="medium"),
            "Short %": st.column_config.TextColumn("Short %", width="small"),
            "Signal": st.column_config.TextColumn("Signal", width="medium"),
            "Summary": st.column_config.TextColumn("Summary", width="large"),
        },
    )

    # Quick stats
    st.markdown("---")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        long_count = sum(1 for r in results_data if r["Signal"] == "CONTRARIAN_LONG")
        st.metric("Contrarian Long", long_count)

    with col2:
        short_count = sum(1 for r in results_data if r["Signal"] == "CONTRARIAN_SHORT")
        st.metric("Contrarian Short", short_count)

    with col3:
        watch_count = sum(1 for r in results_data if r["Signal"] == "WATCH")
        st.metric("Watch", watch_count)

    with col4:
        scores = [float(r["Score"]) for r in results_data]
        avg_score = sum(scores) / len(scores) if scores else 0
        st.metric("Avg Score", f"{avg_score:.1f}")

    # Tip for detailed analysis
    st.info(
        "💡 **Tip:** Switch to the Stock Analyzer page to get detailed analysis of any ticker."
    )
