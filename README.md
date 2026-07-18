# FinSentinel

Real-Time Financial Sentiment Tracker & Predictive API built with Flask.

Scrapes financial news from public RSS feeds and web sources, analyzes sentiment using NLTK VADER, and exposes REST API endpoints with momentum-based market predictions.

## Use Cases

- **Day Traders** — spot sentiment shifts before price moves. An unusual bearish spike on a ticker can be an early sell signal, while a bullish surge may indicate a buying opportunity before the crowd catches on.
- **Portfolio Managers** — monitor sentiment across holdings to decide when to rebalance. Track how sentiment trends correlate with your positions over hours or days.
- **Algorithmic Trading Bots** — plug the `/api/predictions` or `/api/sentiment/by-ticker` endpoints into a trading strategy. Use sentiment as an additional signal alongside technical indicators.
- **Market Researchers** — track how news volume and tone change around earnings calls, product launches, or macro events. Compare sentiment across sectors to spot rotation.
- **Risk Management** — detect rising bearish sentiment on a sector or ticker before a downturn. Set up alerts when sentiment crosses a threshold to trigger hedging decisions.
- **Financial Dashboards** — embed the API into existing tools (Bloomberg Terminal, custom apps, Grafana) for real-time sentiment overlays on top of price charts.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # generates your own secret key
python run.py
```

Dashboard: `http://localhost:5000`
API docs: `http://localhost:5000/api`

No API keys required.

## Architecture

```
app/
├── __init__.py              # Flask app factory, scheduler init
├── models.py                # SQLAlchemy models (4 tables)
├── main.py                  # Dashboard blueprint
├── api/routes.py            # 10 REST API endpoints
├── scraper/news_scraper.py  # RSS + HTML news scraping
├── sentiment/analyzer.py    # VADER sentiment with keyword boosting
├── scheduler/
│   ├── __init__.py          # APScheduler background jobs
│   └── tasks.py             # Aggregation + prediction logic
└── templates/dashboard.html # Live dashboard UI
```

### How It Works

1. **Scrape** — Fetches headlines from MarketWatch, Investing.com, Yahoo Finance, Google News, and CNBC via RSS feeds and HTML parsing
2. **Analyze** — NLTK VADER scores each article's text, boosted by financial keywords (surge, crash, rally, etc.)
3. **Aggregate** — Rolls up sentiment scores into configurable time windows (15m, 1h, 4h, 24h)
4. **Predict** — Compares recent momentum vs older sentiment to generate directional predictions with confidence scores

Runs automatically every 15 minutes in the background.

## Understanding the Results

### Sentiment Scores

Each analyzed article returns these fields:

```json
{
  "compound": 0.7351,
  "positive": 0.342,
  "negative": 0.0,
  "neutral": 0.658,
  "label": "bullish"
}
```

| Field | Range | Meaning |
|---|---|---|
| `compound` | `-1.0` to `+1.0` | Overall sentiment. `+1.0` = extremely positive, `-1.0` = extremely negative, `0.0` = perfectly neutral. This is the primary score. |
| `positive` | `0.0` to `1.0` | Proportion of text that is positive. Higher = more optimistic language. |
| `negative` | `0.0` to `1.0` | Proportion of text that is negative. Higher = more pessimistic language. |
| `neutral` | `0.0` to `1.0` | Proportion of text that is neutral/factual. Financial reporting often scores high here. |
| `label` | string | Auto-classified signal (see below). |

### Signal Labels Explained

#### `bullish` — Compound > +0.05

The news tone is **optimistic**. Language suggests growth, gains, strength, or upward momentum.

**What it means:**
- The article uses words like: surge, rally, beat, upgrade, profit, gain, boom, outperform, recovery
- Market sentiment for this ticker/asset is leaning positive
- More buyers may be entering the market based on this news

**Score ranges:**
| Compound | Strength | Example |
|---|---|---|
| `+0.05` to `+0.25` | Mildly bullish | "Company reports steady earnings" |
| `+0.25` to `+0.50` | Moderately bullish | "Stock gains 5% on strong guidance" |
| `+0.50` to `+0.75` | Strongly bullish | "Revenue surges 30%, beats estimates" |
| `+0.75` to `+1.0` | Extremely bullish | "Record-breaking quarter, stock soars to all-time high" |

---

#### `bearish` — Compound < -0.05

The news tone is **pessimistic**. Language suggests decline, losses, weakness, or downward pressure.

**What it means:**
- The article uses words like: crash, plunge, drop, downgrade, loss, recession, sell, warning, bankrupt
- Market sentiment for this ticker/asset is leaning negative
- Sellers may be reacting to this news

**Score ranges:**
| Compound | Strength | Example |
|---|---|---|
| `-0.05` to `-0.25` | Mildly bearish | "Stock slips on mixed earnings" |
| `-0.25` to `-0.50` | Moderately bearish | "Shares drop 8% after weak forecast" |
| `-0.50` to `-0.75` | Strongly bearish | "Company warns of losses amid market downturn" |
| `-0.75` to `-1.0` | Extremely bearish | "Stock crashes on bankruptcy fears, mass layoffs announced" |

---

#### `neutral` — Compound between -0.05 and +0.05

The news tone is **factual or balanced**. No strong positive or negative signal.

**What it means:**
- The article reports facts without strong opinion: "Fed holds rates steady", "Company announces board meeting"
- Or it has **mixed signals** — equal positive and negative language canceling out
- Or the language is purely informational with no emotional weight

**When to pay attention to neutral:**
- A sudden shift from neutral → bullish or bearish is significant
- A ticker staying neutral while peers are bullish/bearish can mean it's decoupling from the trend
- Neutral with high article count = lots of attention but no consensus yet (could be a breakout coming)

---

### How Signals Combine

The real power is looking at **multiple signals together**:

```
Single article signal:    bullish (compound: +0.62)
                           ↓
Aggregated (1h window):   bullish (avg: +0.38, 70% bullish articles)
                           ↓
Prediction:               bullish (confidence: 0.78, momentum increasing)
```

**Strong signal** = Bullish label + high compound + high bullish% + high confidence prediction
**Weak signal** = Neutral label + low compound + mixed bullish%/bearish%
**Contrarian signal** = Bullish article but bearish aggregation = possible outlier or early reversal

### Aggregated Sentiment

```json
{
  "ticker": "TSLA",
  "window_minutes": 60,
  "avg_compound": 0.3241,
  "avg_positive": 0.28,
  "avg_negative": 0.05,
  "article_count": 12,
  "bullish_pct": 66.67,
  "bearish_pct": 8.33,
  "computed_at": "2026-07-18T12:00:00"
}
```

| Field | Meaning |
|---|---|
| `window_minutes` | Time window used. `15` = last 15 min, `60` = last hour, `240` = last 4h, `1440` = last 24h. |
| `avg_compound` | Average compound score across all articles in the window. Positive = net bullish, negative = net bearish. |
| `article_count` | Number of articles in this window. More articles = higher confidence in the aggregate. |
| `bullish_pct` | Percentage of articles classified as bullish. `>60%` = strong bullish consensus. |
| `bearish_pct` | Percentage of articles classified as bearish. `>60%` = strong bearish consensus. |

### Predictions

```json
{
  "ticker": "TSLA",
  "predicted_direction": "bullish",
  "confidence": 0.78,
  "based_on_articles": 24,
  "based_on_window_minutes": 1440,
  "rationale": "positive momentum in recent headlines; overall bullish sentiment across coverage; increasing news volume"
}
```

| Field | Meaning |
|---|---|
| `predicted_direction` | `bullish` = sentiment trending up, `bearish` = trending down, `neutral` = no clear signal. |
| `confidence` | `0.0` to `1.0`. How confident the model is. `>0.7` = strong signal, `0.5`-`0.7` = moderate, `<0.5` = weak/uncertain. |
| `based_on_articles` | Number of data points used. More articles = more reliable prediction. |
| `rationale` | Human-readable explanation of why this prediction was made. |

**How predictions work:**
The model compares **recent sentiment** (last 1 hour) against **older sentiment** (1-24h ago). If recent headlines are more positive than older ones, it predicts bullish momentum, and vice versa. The confidence increases when:
- There's a strong momentum shift (recent very different from old)
- There's a clear overall bullish/bearish consensus
- News volume is increasing (more coverage = more attention)

**Important caveat:** This is sentiment-based, not financial advice. News sentiment can lag or lead actual price movement unpredictably.

### News Articles

```json
{
  "title": "S&P 500 closes higher on tech rally",
  "source": "MarketWatch",
  "tickers": ["SPY", "NVDA"],
  "sentiment": { "label": "bullish", "compound": 0.62 }
}
```

| Field | Meaning |
|---|---|
| `tickers` | Stock tickers auto-extracted from headline text. Uses a known-ticker database (AAPL, TSLA, etc.) to avoid false positives. |
| `source` | Which feed the article came from: `MarketWatch`, `Investing.com`, `Yahoo Finance`, `Google News Finance`, or `CNBC Markets`. |
| `sentiment` | Inline sentiment score. `null` if pending analysis (triggers auto-analyze on next cycle). |

## API Reference

### Health

```
GET /api/health
```

### News

```
GET /api/news?page=1&per_page=20&source=MarketWatch&ticker=AAPL
```

### Sentiment

```
GET  /api/sentiment/latest?ticker=TSLA&window=60
GET  /api/sentiment/history?ticker=TSLA&window=60&limit=50
GET  /api/sentiment/by-ticker?window=60&limit=50
POST /api/sentiment/analyze
     Body: {"text": "Stock surges on earnings beat", "ticker": "AAPL"}
```

### Predictions

```
GET /api/predictions?ticker=TSLA&limit=20
GET /api/predictions/latest?ticker=TSLA
```

### System

```
GET  /api/stats
POST /api/scrape/trigger    # Manually trigger a scrape cycle
```

## Configuration

All via environment variables (loaded from `.env` file):

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | *(required in prod)* | Flask secret key for sessions. Auto-generated in `.env`. |
| `DATABASE_URL` | `sqlite:///sentiment_tracker.db` | Database connection string. Swap to PostgreSQL for production. |
| `SCRAPER_INTERVAL` | `15` | Scrape frequency in minutes |
| `PORT` | `5000` | Server port |
| `FLASK_DEBUG` | `0` | `1` = debug mode on, `0` = off (use `0` in production) |

### Production Deployment

```bash
# Use gunicorn instead of flask dev server
gunicorn "app:create_app()" --bind 0.0.0.0:5000 --workers 4

# For PostgreSQL, update .env:
DATABASE_URL=postgresql://user:pass@localhost:5432/fin_sentinel
```

`.env` is gitignored — never commit it. Use `.env.example` as a template.

## Database Models

- **Article** — Scraped news headline, summary, source, extracted tickers
- **SentimentScore** — VADER compound/pos/neg/neu scores per article
- **AggregatedSentiment** — Rolled-up sentiment by time window and ticker
- **Prediction** — Directional prediction with confidence and rationale

## Tech Stack

- **Flask** — Web framework
- **SQLAlchemy** — ORM (SQLite, swap to PostgreSQL via `DATABASE_URL`)
- **NLTK VADER** — Sentiment analysis
- **APScheduler** — Background job scheduling
- **feedparser** — RSS feed parsing
- **BeautifulSoup** — HTML scraping
- **Flask-CORS** — Cross-origin support

## License

MIT
