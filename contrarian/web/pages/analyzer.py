"""Stock Analyzer page - single ticker deep analysis."""

from dataclasses import replace

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf


def render_analyzer_page() -> None:
    """Render the stock analyzer page."""
    st.title("🔍 Stock Analyzer")
    st.markdown("Deep analysis of a single stock for contrarian opportunities.")

    # Ticker input
    col1, col2 = st.columns([3, 1])
    with col1:
        ticker = st.text_input(
            "Enter Ticker Symbol",
            placeholder="e.g., AAPL, GME, COIN",
            key="ticker_input",
        ).upper()
    with col2:
        st.write("")  # Spacing
        st.write("")  # Spacing
        analyze_btn = st.button("Analyze", type="primary", use_container_width=True)

    # News sentiment toggle
    fetch_news = st.checkbox("Include AI news sentiment (requires ANTHROPIC_API_KEY)")

    if analyze_btn and ticker:
        _analyze_stock(ticker, fetch_news)
    elif "last_stock" in st.session_state:
        # Show previous analysis
        _display_analysis(
            st.session_state["last_stock"],
            st.session_state["last_result"],
        )


def _analyze_stock(ticker: str, fetch_news: bool) -> None:
    """Fetch and analyze a stock."""
    from contrarian.analysis.scoring import calculate_contrarian_score
    from contrarian.data import InvalidTickerError, fetch_stock

    try:
        with st.spinner(f"Fetching data for {ticker}..."):
            stock = fetch_stock(ticker)
            result = calculate_contrarian_score(stock)

        # Fetch news sentiment if requested
        if fetch_news:
            with st.spinner("Analyzing news sentiment..."):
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

        # Store in session state for persistence
        st.session_state["last_stock"] = stock
        st.session_state["last_result"] = result

        _display_analysis(stock, result)

    except InvalidTickerError:
        st.error(f"❌ Invalid ticker: {ticker}")
    except Exception as e:
        st.error(f"❌ Error: {e}")


def _display_analysis(stock, result) -> None:
    """Display the stock analysis."""
    st.markdown("---")

    # Header with signal
    signal_colors = {
        "CONTRARIAN_LONG": "green",
        "CONTRARIAN_SHORT": "red",
        "WATCH": "orange",
        "NEUTRAL": "gray",
    }
    signal_color = signal_colors.get(result.signal, "gray")

    col1, col2 = st.columns([3, 1])
    with col1:
        st.header(f"{stock.ticker}")
    with col2:
        st.markdown(
            f'<h2 style="color: {signal_color}; text-align: right;">{result.signal}</h2>',
            unsafe_allow_html=True,
        )

    # Price Context Section
    _render_price_context(stock)

    # Earnings Warning
    _render_earnings_warning(stock)

    # Scores Section
    _render_scores(result)

    # IV Percentile
    _render_iv_percentile(stock)

    # News Sentiment
    _render_news_sentiment(stock)

    # Summary
    st.info(f"**Summary:** {result.summary}")

    # Detailed sections in tabs
    tab1, tab2, tab3, tab4 = st.tabs(
        ["📈 Price Chart", "📊 Metrics", "🏛️ Top Holders", "📝 Signals"]
    )

    with tab1:
        _render_price_chart(stock.ticker)

    with tab2:
        _render_metrics(stock)

    with tab3:
        _render_holders(stock)

    with tab4:
        _render_signals(result)


def _render_price_context(stock) -> None:
    """Render price context section."""
    st.subheader("💰 Price Context")

    col1, col2, col3, col4 = st.columns(4)

    # Calculate % from high
    pct_from_high = 0
    range_pct = 0
    if stock.fifty_two_week_high > stock.fifty_two_week_low:
        pct_from_high = (
            (stock.price - stock.fifty_two_week_high) / stock.fifty_two_week_high
        ) * 100
        range_pct = (
            (stock.price - stock.fifty_two_week_low)
            / (stock.fifty_two_week_high - stock.fifty_two_week_low)
        ) * 100

    with col1:
        st.metric(
            "Current Price",
            f"${stock.price:.2f}",
            f"{pct_from_high:.1f}% from 52W high",
        )

    with col2:
        st.metric("52-Week Low", f"${stock.fifty_two_week_low:.2f}")

    with col3:
        st.metric("52-Week High", f"${stock.fifty_two_week_high:.2f}")

    with col4:
        st.metric("Range Position", f"{range_pct:.0f}%")

    # Performance metrics
    if any(
        [
            stock.price_change_1m,
            stock.price_change_3m,
            stock.price_change_6m,
            stock.price_change_1y,
        ]
    ):
        st.markdown("**Performance:**")
        perf_cols = st.columns(4)
        with perf_cols[0]:
            if stock.price_change_1m is not None:
                delta_color = "normal" if stock.price_change_1m >= 0 else "inverse"
                st.metric("1 Month", f"{stock.price_change_1m:+.1f}%", delta_color=delta_color)
        with perf_cols[1]:
            if stock.price_change_3m is not None:
                delta_color = "normal" if stock.price_change_3m >= 0 else "inverse"
                st.metric("3 Months", f"{stock.price_change_3m:+.1f}%", delta_color=delta_color)
        with perf_cols[2]:
            if stock.price_change_6m is not None:
                delta_color = "normal" if stock.price_change_6m >= 0 else "inverse"
                st.metric("6 Months", f"{stock.price_change_6m:+.1f}%", delta_color=delta_color)
        with perf_cols[3]:
            if stock.price_change_1y is not None:
                delta_color = "normal" if stock.price_change_1y >= 0 else "inverse"
                st.metric("1 Year", f"{stock.price_change_1y:+.1f}%", delta_color=delta_color)


def _render_earnings_warning(stock) -> None:
    """Render earnings proximity warning."""
    if stock.days_to_earnings is None:
        return

    days = stock.days_to_earnings
    date_str = (
        stock.next_earnings_date.strftime("%b %d, %Y")
        if stock.next_earnings_date
        else ""
    )

    if days <= 7:
        st.error(f"⚠️ **EARNINGS IN {days} DAYS** ({date_str}) - High event risk!")
    elif days <= 14:
        st.warning(f"📅 Earnings in {days} days ({date_str})")
    elif days <= 30:
        st.info(f"📅 Earnings: {date_str} ({days} days)")


def _render_scores(result) -> None:
    """Render scores section."""
    st.subheader("📊 Contrarian Scores")

    col1, col2, col3 = st.columns(3)

    position_colors = {
        "crowded_long": "🔴",
        "crowded_short": "🟢",
        "neutral": "⚪",
    }
    position_emoji = position_colors.get(result.sentiment.position, "⚪")

    with col1:
        st.metric(
            "Sentiment Score",
            f"{result.sentiment.concentration_score:.1f}",
            f"{position_emoji} {result.sentiment.position}",
        )

    with col2:
        st.metric(
            "Fundamentals Score",
            f"{result.fundamentals.divergence_score:.1f}",
        )

    with col3:
        st.metric(
            "Combined Score",
            f"{result.contrarian_score:.1f}",
            result.signal,
        )

    # Progress bars for scores
    st.progress(result.sentiment.concentration_score / 100, text="Sentiment")
    st.progress(result.fundamentals.divergence_score / 100, text="Fundamentals")
    st.progress(result.contrarian_score / 100, text="Combined")


def _render_iv_percentile(stock) -> None:
    """Render IV percentile."""
    if stock.current_iv is None:
        return

    st.subheader("📉 Implied Volatility")

    iv_pct = stock.iv_percentile or 0

    col1, col2 = st.columns([2, 1])
    with col1:
        st.progress(iv_pct / 100)
    with col2:
        if iv_pct >= 70:
            st.error(f"**{iv_pct}%** - Elevated Fear")
        elif iv_pct >= 50:
            st.warning(f"**{iv_pct}%** - Moderate")
        elif iv_pct >= 30:
            st.info(f"**{iv_pct}%** - Low")
        else:
            st.success(f"**{iv_pct}%** - Complacency")


def _render_news_sentiment(stock) -> None:
    """Render news sentiment."""
    if stock.news_sentiment is None:
        return

    st.subheader("📰 News Sentiment")

    sentiment_styles = {
        "bullish": ("🟢", "success"),
        "bearish": ("🔴", "error"),
        "neutral": ("⚪", "info"),
        "mixed": ("🟡", "warning"),
    }
    emoji, style = sentiment_styles.get(stock.news_sentiment, ("📰", "info"))

    narrative = stock.news_narrative or "No narrative available"

    if style == "success":
        st.success(f"{emoji} **{stock.news_sentiment.capitalize()}** - \"{narrative}\"")
    elif style == "error":
        st.error(f"{emoji} **{stock.news_sentiment.capitalize()}** - \"{narrative}\"")
    elif style == "warning":
        st.warning(f"{emoji} **{stock.news_sentiment.capitalize()}** - \"{narrative}\"")
    else:
        st.info(f"{emoji} **{stock.news_sentiment.capitalize()}** - \"{narrative}\"")


def _render_price_chart(ticker: str) -> None:
    """Render interactive price chart."""
    try:
        yf_ticker = yf.Ticker(ticker)
        hist = yf_ticker.history(period="1y")

        if hist.empty:
            st.warning("No historical data available")
            return

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=hist.index,
                y=hist["Close"],
                mode="lines",
                name="Price",
                line=dict(color="#1f77b4", width=2),
            )
        )

        fig.update_layout(
            title="52-Week Price History",
            xaxis_title="Date",
            yaxis_title="Price ($)",
            height=400,
            showlegend=False,
            hovermode="x unified",
        )

        st.plotly_chart(fig, use_container_width=True)

    except Exception as e:
        st.error(f"Could not load chart: {e}")


def _render_metrics(stock) -> None:
    """Render detailed metrics."""
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Valuation:**")
        metrics_data = {
            "P/E Ratio": f"{stock.pe_ratio:.2f}" if stock.pe_ratio else "N/A",
            "P/B Ratio": f"{stock.pb_ratio:.2f}" if stock.pb_ratio else "N/A",
            "Market Cap": _format_market_cap(stock.market_cap),
        }
        for label, value in metrics_data.items():
            st.write(f"- {label}: **{value}**")

        # Sector comparison if available
        if stock.sector and stock.pe_vs_sector is not None:
            st.markdown(f"**Sector: {stock.sector}**")
            discount = "discount" if stock.pe_vs_sector < 0 else "premium"
            st.write(f"- P/E vs Sector: **{stock.pe_vs_sector:+.1f}%** ({discount})")
            if stock.pb_vs_sector is not None:
                discount = "discount" if stock.pb_vs_sector < 0 else "premium"
                st.write(f"- P/B vs Sector: **{stock.pb_vs_sector:+.1f}%** ({discount})")

    with col2:
        st.markdown("**Fundamentals:**")
        st.write(
            f"- Revenue Growth: **{stock.revenue_growth * 100:.1f}%**"
            if stock.revenue_growth
            else "- Revenue Growth: **N/A**"
        )
        st.write(
            f"- Profit Margin: **{stock.profit_margin * 100:.1f}%**"
            if stock.profit_margin
            else "- Profit Margin: **N/A**"
        )

        st.markdown("**Ownership & Sentiment:**")
        st.write(
            f"- Short Interest: **{stock.short_interest_pct * 100:.1f}%**"
            if stock.short_interest_pct
            else "- Short Interest: **N/A**"
        )
        st.write(f"- Insider Buys: **{stock.insider_buys}**")
        st.write(f"- Insider Sells: **{stock.insider_sells}**")


def _render_holders(stock) -> None:
    """Render top holders table."""
    if not stock.top_holders:
        st.info("No institutional holder data available")
        return

    holders_data = []
    for h in stock.top_holders:
        holders_data.append(
            {
                "Institution": h.name,
                "Shares": _format_shares(h.shares),
                "% Held": f"{h.pct_held:.2f}%",
                "Change": f"{h.change_pct:+.1f}%" if h.change_pct else "N/A",
            }
        )

    df = pd.DataFrame(holders_data)
    st.dataframe(df, use_container_width=True, hide_index=True)


def _render_signals(result) -> None:
    """Render all signals."""
    all_signals = result.sentiment.signals + result.fundamentals.signals

    if not all_signals:
        st.info("No significant signals detected")
        return

    st.markdown("**Sentiment Signals:**")
    for signal in result.sentiment.signals:
        st.write(f"- {signal}")

    st.markdown("**Fundamental Signals:**")
    for signal in result.fundamentals.signals:
        st.write(f"- {signal}")


def _format_market_cap(value: float) -> str:
    """Format market cap as human readable."""
    if value >= 1e12:
        return f"${value / 1e12:.2f}T"
    elif value >= 1e9:
        return f"${value / 1e9:.2f}B"
    elif value >= 1e6:
        return f"${value / 1e6:.2f}M"
    return f"${value:,.0f}"


def _format_shares(value: int) -> str:
    """Format shares as human readable."""
    if value >= 1e9:
        return f"{value / 1e9:.1f}B"
    elif value >= 1e6:
        return f"{value / 1e6:.1f}M"
    elif value >= 1e3:
        return f"{value / 1e3:.1f}K"
    return str(value)
