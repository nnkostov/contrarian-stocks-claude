# Contrarian Screener V2: Quick Wins Session Script

These are the highest-impact improvements you can add in a single Claude Code session. Do these before the full V2 build.

---

## Quick Win 1: IV Percentile (Fear/Greed in Options)

**Why it matters**: High IV percentile = market pricing in fear. If a stock is hated AND IV is elevated, the contrarian setup is stronger because pessimism is priced into options too.

### Prompt
```
Add implied volatility analysis to the Stock model and analysis:

1. In data/yahoo.py, add a method to fetch options data:
   - Get the at-the-money call and put for the nearest expiry
   - Calculate current IV (use the average of call/put IV)
   - Get historical IV for the past 52 weeks
   - Calculate IV percentile (where current IV sits in 52-week range)

2. Add to Stock model:
   - current_iv: float | None
   - iv_percentile: int | None (0-100)

3. In analysis/sentiment.py, incorporate IV into scoring:
   - If crowded_short AND iv_percentile > 70: boost contrarian score by 10
   - If crowded_long AND iv_percentile < 30: boost contrarian score by 5
   - Add signal: "IV at 85th percentile (fear elevated)" or "IV at 15th percentile (complacency)"

4. Update the analyze command output to show IV percentile with a visual indicator:
   IV Percentile: ████████░░ 78% (elevated fear)
```

---

## Quick Win 2: Earnings Proximity Warning

**Why it matters**: Contrarian positions into earnings are higher risk/reward. You need to know if there's a binary event coming.

### Prompt
```
Add earnings date tracking:

1. In data/yahoo.py, fetch the next earnings date using yfinance:
   - ticker.calendar property has earnings dates
   - Calculate days until next earnings

2. Add to Stock model:
   - next_earnings_date: date | None
   - days_to_earnings: int | None

3. In the analyze output, add an earnings warning section:
   - If earnings within 7 days: "⚠️ EARNINGS IN 5 DAYS - High event risk"
   - If earnings within 14 days: "📅 Earnings in 12 days"
   - If earnings within 30 days: "Earnings: March 15 (28 days)"

4. Add a flag to the screen command: --exclude-earnings-soon
   This filters out stocks reporting within 14 days for those who want to avoid event risk.

5. Add the opposite flag: --catalyst-soon
   This ONLY shows stocks with earnings within 30 days (for those who want the catalyst).
```

---

## Quick Win 3: Top Institutional Holders

**Why it matters**: Seeing who owns the stock gives context. If Bridgewater just took a new position in a hated stock, that's meaningful.

### Prompt
```
Add top holders information:

1. In data/yahoo.py, add a method to fetch institutional holders:
   - yfinance provides ticker.institutional_holders
   - Get top 5 holders with their position sizes and % of shares
   - Note any that are new positions (if available)

2. Create a new dataclass HolderInfo:
   - name: str
   - shares: int
   - pct_held: float
   - change_pct: float | None (quarter-over-quarter change)

3. Add to Stock model:
   - top_holders: list[HolderInfo]

4. In the analyze --deep output, add a section:
   
   Top Institutional Holders:
   ┌──────────────────────┬────────────┬─────────┬──────────┐
   │ Institution          │ Shares     │ % Held  │ Change   │
   ├──────────────────────┼────────────┼─────────┼──────────┤
   │ Vanguard Group       │ 45.2M      │ 8.2%    │ +2.1%    │
   │ BlackRock            │ 38.1M      │ 6.9%    │ -0.5%    │
   │ Bridgewater          │ 12.3M      │ 2.2%    │ NEW      │
   └──────────────────────┴────────────┴─────────┴──────────┘

5. Add a signal if a notable fund (from a configurable list of "smart money" funds) has a position:
   "Notable: Pershing Square holds 4.2% position"
```

---

## Quick Win 4: Simple News Sentiment via Claude

**Why it matters**: A one-line sentiment summary from recent news helps you quickly gauge the narrative without reading 20 articles.

### Prompt
```
Add Claude-powered news sentiment analysis:

1. Create data/news.py:
   - Use the free tier of NewsAPI (https://newsapi.org) or Google News RSS
   - Fetch the 10 most recent headlines for a ticker
   - Return list of headline strings with source and date

2. Create analysis/llm_sentiment.py:
   - Function: analyze_news_sentiment(ticker: str, headlines: list[str]) -> NewsSentiment
   - Use the Anthropic Python SDK to call Claude
   - Prompt:
     "Given these recent headlines about {ticker}, provide:
      1. Overall sentiment: bullish / bearish / neutral / mixed
      2. Dominant narrative in 10 words or less
      3. Any narrative shift detected (yes/no and brief explanation if yes)
      Respond in JSON format."
   - Parse the response into a NewsSentiment dataclass

3. Add to Stock model:
   - news_sentiment: Literal["bullish", "bearish", "neutral", "mixed"] | None
   - news_narrative: str | None

4. In analyze output, add a one-liner:
   📰 News Sentiment: Bearish - "Concerns over regulatory scrutiny dominate"

5. Make this optional with a --with-news flag since it requires an API call:
   contrarian analyze COIN --with-news

6. Require ANTHROPIC_API_KEY in config (users can use their existing key).
```

---

## Quick Win 5: Historical Price Context

**Why it matters**: "This stock is hated" hits different when you see it's also down 70% from highs.

### Prompt
```
Add price context to the analysis:

1. In data/yahoo.py, fetch additional price data:
   - Current price (already have)
   - 52-week high and low (already have)
   - Price 1 month ago, 3 months ago, 6 months ago, 1 year ago
   - All-time high (if available)

2. Add to Stock model:
   - price_vs_52w_high: float (percentage from high, e.g., -45.2)
   - price_change_1m: float
   - price_change_3m: float
   - price_change_6m: float
   - price_change_1y: float

3. In analyze output, add a price context section:
   
   Price Context:
   Current: $142.50 (▼ 38% from 52-week high of $230.00)
   
   Performance: 1M: -8.2% | 3M: -22.5% | 6M: -35.1% | 1Y: -41.2%
   
   [Simple ASCII sparkline or bar showing where current price sits in 52-week range]
   52W Range: $98 |████████░░░░░░░░░░░░| $230
                          ▲ $142.50

4. Add to contrarian scoring logic:
   - If crowded_short AND price_vs_52w_high < -50%: boost score (capitulation territory)
   - If crowded_long AND price near 52w high: boost score (potential blow-off top)
```

---

## Quick Win 6: Sector Comparison

**Why it matters**: A P/E of 25 means nothing in isolation. Is that cheap or expensive for this sector?

### Prompt
```
Add sector-relative valuation context:

1. In universes/tickers.py, add sector mappings:
   - Map each S&P 500 stock to its GICS sector
   - You can get this from Wikipedia S&P 500 table or yfinance

2. In data/yahoo.py, add a method to get sector median valuations:
   - For a given sector, calculate median P/E, P/B, EV/EBITDA
   - Cache this data (it doesn't change much day-to-day)

3. Add to Stock model:
   - sector: str
   - pe_vs_sector: float | None (e.g., -20.5 means 20.5% below sector median)
   - pb_vs_sector: float | None

4. In analyze output, show relative valuation:
   
   Valuation vs. Sector (Financials):
   P/E:  18.2 (sector median: 22.5) → 19% discount
   P/B:  1.1  (sector median: 1.4)  → 21% discount
   
5. In contrarian scoring:
   - If crowded_short AND trading at >20% discount to sector: boost score
   - Add signal: "Trading at 25% P/E discount to sector median"
```

---

## Running All Quick Wins

After implementing all six, your analyze output becomes much richer:

```
$ contrarian analyze COIN --deep --with-news

╭──────────────────────────────────────────────────────────────────╮
│                         COIN - Coinbase                          │
╰──────────────────────────────────────────────────────────────────╯

Price: $142.50 (▼ 38% from 52-week high)
52W Range: $98 |████████░░░░░░░░░░░░| $230
Performance: 1M: -8% | 3M: -23% | 6M: -35% | 1Y: -41%

📅 Earnings in 18 days (Feb 15)

┌─────────────────────────────────────────────────────────────────┐
│ SENTIMENT ANALYSIS                                              │
├─────────────────────────────────────────────────────────────────┤
│ Position: CROWDED SHORT                                         │
│ Concentration Score: 82/100                                     │
│                                                                 │
│ Signals:                                                        │
│ • Short interest at 18.2% of float (heavily shorted)           │
│ • Only 24% analyst buy ratings (negative consensus)            │
│ • IV at 78th percentile (fear elevated)                        │
│ • Insider buying: CFO purchased $2.1M in last 30 days          │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ FUNDAMENTAL ANALYSIS                                            │
├─────────────────────────────────────────────────────────────────┤
│ Divergence Score: 71/100                                        │
│                                                                 │
│ Valuation vs. Sector (Financials):                             │
│ P/E: 18.2 (sector: 22.5) → 19% discount                        │
│ P/B: 1.1  (sector: 1.4)  → 21% discount                        │
│                                                                 │
│ Signals:                                                        │
│ • Trading at 20% discount to sector median P/E                 │
│ • Cash position strong ($5.2B, no debt concerns)               │
│ • Revenue growth positive despite sentiment                     │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│ SMART MONEY                                                     │
├─────────────────────────────────────────────────────────────────┤
│ Top Holders:                                                    │
│ • Vanguard (8.2%) • BlackRock (6.9%) • ARK Invest (4.1% ▲NEW) │
│                                                                 │
│ Notable: ARK Invest initiated new position this quarter        │
└─────────────────────────────────────────────────────────────────┘

📰 News: Bearish - "Regulatory concerns dominate, SEC lawsuit ongoing"

═══════════════════════════════════════════════════════════════════
CONTRARIAN SCORE: 84/100                    Signal: CONTRARIAN LONG
═══════════════════════════════════════════════════════════════════

Summary: Heavily shorted with negative sentiment, but fundamentals 
stabilizing and trading at sector discount. Insider buying and ARK 
accumulation suggest smart money sees value. Earnings catalyst in 
18 days could force re-rating.
```

---

## Time Estimate

| Quick Win | Time |
|-----------|------|
| IV Percentile | 45 min |
| Earnings Date | 30 min |
| Top Holders | 45 min |
| News Sentiment | 1 hour |
| Price Context | 30 min |
| Sector Comparison | 1 hour |
| **Total** | **~5 hours** |

You can do all of this in a single afternoon Claude Code session.
