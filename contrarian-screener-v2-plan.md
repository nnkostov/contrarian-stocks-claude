# Contrarian Screener V2: Sophistication Upgrades

You've got the foundation. Now let's make it actually smart.

---

## Overview: What Makes a Contrarian Signal Actually Predictive?

The V1 screener finds *where* the crowd is concentrated. V2 answers the harder question: **when is the crowd actually wrong?**

Key insight: Crowded positions unwind when there's a **catalyst** that forces re-evaluation. V2 adds catalyst detection, smarter money tracking, and signal quality scoring.

---

## Enhancement 1: Smart Money Divergence

### The Idea
Retail sentiment and analyst ratings are noisy. What matters more: what are funds with actual track records doing?

### Implementation

#### 1.1 — 13F Filing Tracker
```
Add a new data source: data/sec_13f.py

Track quarterly 13F filings from top-performing funds:
- Parse SEC EDGAR for 13F-HR filings
- Focus on funds with strong long-term returns (Pershing Square, Greenlight, etc.)
- Calculate: position changes quarter-over-quarter
- Flag: "Smart money accumulating" or "Smart money exiting"

New signals:
- SMART_MONEY_BUYING: 3+ tracked funds added/increased position
- SMART_MONEY_SELLING: 3+ tracked funds reduced/exited position
- DIVERGENCE: Smart money buying what retail hates (or vice versa)
```

#### 1.2 — Insider Transaction Quality
```
Not all insider buys are equal. Enhance insider analysis:

Weight insider transactions by:
- Role: CEO/CFO buys > Director buys > 10% owner buys
- Size: Buys > $500K matter more than $50K
- Clustering: Multiple insiders buying together = stronger signal
- History: Insiders with good timing track records

New metric: insider_signal_strength (0-100)
```

#### 1.3 — Institutional Ownership Changes
```
Track quarterly changes in institutional ownership:
- Rising institutional ownership + falling price = accumulation
- Falling institutional ownership + rising price = distribution

Compare to historical patterns for the stock.
```

---

## Enhancement 2: Options Flow Intelligence

### The Idea
Options market often leads stock moves. Unusual options activity = someone knows something (or thinks they do).

### Implementation

#### 2.1 — Unusual Options Activity Scanner
```
Add data source: data/options_flow.py

Data sources (pick based on budget):
- Free: Barchart unusual options (scrape)
- Paid: Unusual Whales API, FlowAlgo, or Tradier

Track:
- Large premium trades (>$100K)
- Unusual volume (>5x average)
- Sweep orders (urgency signal)
- Put/call ratio vs historical

New signals:
- UNUSUAL_CALLS: Big money betting on upside
- UNUSUAL_PUTS: Big money betting on downside  
- OPTIONS_SENTIMENT_DIVERGENCE: Options flow contradicts stock sentiment
```

#### 2.2 — Options-Implied Expectations
```
Calculate implied move from options prices:
- IV percentile (is fear/greed priced in?)
- Skew (puts vs calls pricing)
- Term structure (near-term vs long-term expectations)

Flag: "Implied volatility at 52-week high" or "Options pricing complacency"
```

---

## Enhancement 3: Catalyst Detection

### The Idea
Contrarian positions need catalysts to work. A hated stock can stay hated forever without something to change the narrative.

### Implementation

#### 3.1 — Earnings Catalyst
```
Add data source: data/earnings.py

Track:
- Days until next earnings
- Historical earnings surprise rate
- Whisper numbers vs consensus (if available)
- Post-earnings drift patterns

Flag upcoming catalysts:
- EARNINGS_SOON: Reporting within 14 days
- BEAT_HISTORY: Has beaten estimates 4+ of last 6 quarters
- ESTIMATE_REVISIONS: Analysts revising up/down recently
```

#### 3.2 — Corporate Event Detection
```
Monitor for potential catalysts:
- Investor days / analyst days scheduled
- M&A rumors or confirmed activity
- Management changes
- Activist involvement (13D filings)
- Buyback announcements
- Dividend changes

Data sources:
- SEC filings (8-K, 13D)
- News API (NewsAPI, or scrape major sources)
```

#### 3.3 — Sector/Macro Catalysts
```
Track sector-level catalysts that could lift boats:
- Sector ETF flows
- Regulatory changes
- Commodity price moves (for relevant sectors)
- Interest rate sensitivity

Example: "Biotech sector seeing ETF inflows despite stock being hated"
```

---

## Enhancement 4: AI-Powered Analysis

### The Idea
Use Claude API to analyze unstructured data that's hard to quantify.

### Implementation

#### 4.1 — Earnings Call Sentiment
```
Add module: analysis/llm_analysis.py

After each earnings call:
1. Fetch transcript (from Seeking Alpha or paid API)
2. Send to Claude API with prompt:
   "Analyze this earnings call. Score management tone (1-10), 
    identify key concerns raised by analysts, note any guidance 
    changes, and flag any unusual language or defensiveness."
3. Store structured output

New metrics:
- management_confidence_score
- analyst_concern_topics: list[str]
- guidance_direction: up/down/maintained
```

#### 4.2 — News Sentiment Aggregation
```
For each stock, periodically:
1. Fetch recent news headlines (NewsAPI or Google News)
2. Send to Claude API:
   "Classify each headline as positive/negative/neutral for the stock.
    Identify the dominant narrative. Note any narrative shifts."
3. Track sentiment over time

Detect: "Narrative starting to shift" (sentiment improving while stock still hated)
```

#### 4.3 — Bull/Bear Case Generator
```
Add command: contrarian thesis <TICKER>

Use Claude API to generate:
- Steelman bull case (best arguments for longs)
- Steelman bear case (best arguments for shorts)
- Key debates / open questions
- What would change your mind (either direction)

This helps you pressure-test the contrarian thesis before acting.
```

---

## Enhancement 5: Backtesting & Signal Quality

### The Idea
Not all contrarian signals are equal. Track which ones actually work.

### Implementation

#### 5.1 — Historical Signal Tracking
```
Add module: analysis/backtest.py

Store every signal generated with:
- Date generated
- Stock, score, signal type
- Price at signal
- 1-week, 1-month, 3-month, 6-month forward returns

Build a database over time to answer:
- What's the win rate for CONTRARIAN_LONG signals with score > 80?
- Which signal components are most predictive?
- Does smart money divergence improve returns?
```

#### 5.2 — Signal Quality Score
```
Based on backtesting, assign quality scores:

signal_quality = weighted average of:
- Base contrarian score (what you have now)
- Smart money alignment (+20 if funds agree)
- Catalyst presence (+15 if earnings within 30 days)
- Options flow confirmation (+10 if options agree)
- Historical hit rate for this signal type

Show: "Score: 82 (Quality: A)" vs "Score: 82 (Quality: C)"
```

#### 5.3 — Regime Detection
```
Contrarian strategies work better in some market regimes than others.

Track:
- VIX level (high vol = mean reversion works better)
- Market breadth
- Risk-on vs risk-off environment

Adjust signal confidence based on regime:
"Note: Contrarian long signals have 65% hit rate in current low-vol regime 
vs 78% historical average in high-vol regimes"
```

---

## Enhancement 6: Portfolio-Level Intelligence

### The Idea
Individual signals are useful, but you need portfolio context.

### Implementation

#### 6.1 — Correlation Analysis
```
When showing opportunities, also show:
- Correlation to existing watchlist
- Sector concentration warnings
- Factor exposures (value, momentum, quality, etc.)

"Warning: 4 of your top 5 contrarian longs are highly correlated (all financials)"
```

#### 6.2 — Position Sizing Suggestions
```
Based on:
- Signal quality score
- Conviction level
- Correlation to existing positions
- Volatility

Suggest: "Standard position" vs "Half size (lower quality)" vs "Larger position (high quality + uncorrelated)"
```

#### 6.3 — Portfolio Contrarian Score
```
Aggregate metric for your watchlist:
- How contrarian is your overall portfolio?
- Are you actually diverging from consensus or closet indexing?
- Net exposure to crowded longs vs crowded shorts
```

---

## Enhancement 7: Real-Time Monitoring

### The Idea
Contrarian setups develop over time. Monitor for changes.

### Implementation

#### 7.1 — Alert System
```
Add command: contrarian alerts start (runs as background daemon)

Alert triggers:
- Score change > 10 points
- Smart money filing detected (13F, 13D)
- Unusual options activity spike
- Price approaching key technical level
- Earnings in 7 days

Delivery: Desktop notification, email, or Slack webhook
```

#### 7.2 — Sentiment Shift Detection
```
Track sentiment metrics daily for watchlist:
- Analyst rating changes
- Short interest changes (bi-weekly)
- Social sentiment trend

Alert: "COIN sentiment improving: short interest down 3%, 2 analyst upgrades this week"
```

---

## New Commands (V2)

```bash
# Smart money analysis
contrarian smartmoney <TICKER>        # Show 13F holders, insider quality, institutional changes

# Options intelligence
contrarian options <TICKER>           # Show unusual activity, IV percentile, skew

# Catalyst calendar
contrarian catalysts [--days 30]      # Show upcoming catalysts for watchlist

# AI-powered thesis
contrarian thesis <TICKER>            # Generate bull/bear cases with Claude

# Backtesting
contrarian backtest [--months 6]      # Show historical signal performance
contrarian signals history            # Browse past signals and outcomes

# Portfolio view
contrarian portfolio                  # Analyze watchlist as portfolio
contrarian portfolio correlations     # Show correlation matrix

# Enhanced screening
contrarian screen --universe sp500 \
  --smart-money-buying \              # Only show where funds are accumulating  
  --catalyst-soon \                   # Only show with upcoming catalyst
  --options-confirm                   # Only show where options flow agrees
```

---

## Implementation Roadmap

### Week 1: Smart Money Layer
```
Day 1-2: 13F filing parser (SEC EDGAR)
Day 3: Insider transaction quality scoring
Day 4: Institutional ownership tracking
Day 5: Integrate into scoring, add smartmoney command
```

### Week 2: Options Intelligence
```
Day 1-2: Options data source integration
Day 3: Unusual activity detection
Day 4: IV percentile and skew calculations
Day 5: Integrate into scoring, add options command
```

### Week 3: Catalyst Detection
```
Day 1-2: Earnings calendar and estimate tracking
Day 3: Corporate event detection (8-K parser)
Day 4: Sector catalyst tracking
Day 5: Add catalysts command, integrate into output
```

### Week 4: AI Analysis
```
Day 1-2: Claude API integration for earnings call analysis
Day 3: News sentiment aggregation
Day 4: Thesis generator
Day 5: Polish and test
```

### Week 5: Backtesting & Quality
```
Day 1-2: Signal storage and tracking
Day 3: Historical performance analysis
Day 4: Signal quality scoring
Day 5: Regime detection
```

### Week 6: Portfolio & Alerts
```
Day 1-2: Portfolio correlation analysis
Day 3: Position sizing logic
Day 4: Alert system (background daemon)
Day 5: Final integration and documentation
```

---

## Data Sources Summary (V2)

| Data | Free Option | Paid Option |
|------|-------------|-------------|
| 13F Filings | SEC EDGAR (free) | WhaleWisdom API |
| Options Flow | Barchart (scrape) | Unusual Whales, FlowAlgo |
| Earnings Dates | Yahoo Finance | Earnings Whispers |
| Transcripts | Seeking Alpha (limited) | Quartr, AlphaSense |
| News | NewsAPI (limited free) | Benzinga, Refinitiv |
| Insider Transactions | SEC EDGAR | OpenInsider |

---

## Architecture Changes

```
contrarian/
├── data/
│   ├── ... (existing)
│   ├── sec_13f.py          # NEW: 13F filing parser
│   ├── options_flow.py     # NEW: Options data
│   ├── earnings.py         # NEW: Earnings calendar
│   ├── news.py             # NEW: News aggregation
│   └── corporate_events.py # NEW: 8-K, 13D parser
├── analysis/
│   ├── ... (existing)
│   ├── smart_money.py      # NEW: Institutional analysis
│   ├── options.py          # NEW: Options analysis
│   ├── catalysts.py        # NEW: Catalyst scoring
│   ├── llm_analysis.py     # NEW: Claude API integration
│   └── backtest.py         # NEW: Signal tracking
├── portfolio/              # NEW
│   ├── __init__.py
│   ├── correlation.py
│   └── sizing.py
└── alerts/                 # NEW
    ├── __init__.py
    ├── daemon.py
    └── triggers.py
```

---

## Quick Wins (Do These First)

If you want fast improvements before the full V2 build:

### 1. Add IV Percentile (30 min)
```
Use yfinance to get current IV and compare to 52-week range.
Add to output: "IV Percentile: 85% (fear elevated)"
```

### 2. Add Earnings Date (30 min)
```
yfinance includes next earnings date.
Add to output: "Earnings in 12 days" with warning flag if soon.
```

### 3. Add 13F Top Holders (1 hour)
```
Scrape Finviz or Yahoo for top institutional holders.
Show: "Top holders: Vanguard, BlackRock, Bridgewater (NEW this quarter)"
```

### 4. Add Simple News Sentiment (1 hour)
```
Fetch headlines from NewsAPI.
Send to Claude: "Rate overall sentiment: bullish/bearish/neutral"
Add to output as one-liner.
```

---

## Success Metrics

V2 is successful when:

1. **Signal quality improves**: Backtested hit rate > 55% for high-quality signals
2. **False positives decrease**: Smart money filter removes value traps
3. **Timing improves**: Catalyst detection helps with entry timing
4. **Thesis quality improves**: AI summaries save research time
5. **You trust it**: You'd actually size up on high-quality signals

---

## Final Thought

The V1 screener answers: "Where is everyone positioned?"

The V2 screener answers: "Where is everyone positioned, are the smart people diverging, is there a catalyst coming, and historically, how often does this setup work?"

That's the difference between a toy and a tool.
