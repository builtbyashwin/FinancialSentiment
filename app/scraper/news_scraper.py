import re
import logging
from datetime import datetime

import feedparser
import requests
from bs4 import BeautifulSoup
from dateutil import parser as dateparser

from app import db
from app.models import Article

logger = logging.getLogger(__name__)

RSS_FEEDS = {
    "Yahoo Finance": "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%s&region=US&lang=en-US",
    "Google News Finance": "https://news.google.com/rss/search?q=%s+stock+market&hl=en-US&gl=US&ceid=US:en",
    "MarketWatch": "https://feeds.marketwatch.com/marketwatch/topstories/",
    "Investing.com": "https://www.investing.com/rss/news.rss",
}

NEWS_WEBSITES = [
    {
        "name": "CNBC Markets",
        "url": "https://www.cnbc.com/world-markets/",
        "selectors": {"article": "Card-title", "link": "a"},
    },
]

TICKER_PATTERN = re.compile(r"(?:^|[\s$])([A-Z]{1,5})(?:[\s.,;:!?]|$)")

NON_TICKERS = {
    "A", "I", "S", "M", "T", "B", "D", "F", "G", "H", "J", "K", "L", "N",
    "O", "P", "Q", "R", "U", "V", "W", "X", "Y", "Z",
    "THE", "AND", "FOR", "ARE", "BUT", "NOT", "YOU", "ALL", "CAN", "HER",
    "WAS", "ONE", "OUR", "OUT", "HAS", "HIS", "HOW", "MAN", "NEW", "NOW",
    "OLD", "SEE", "WAY", "WHO", "DID", "GET", "HIT", "LET", "SAY", "SHE",
    "TOO", "USE", "CEO", "CFO", "CTO", "IPO", "ETF", "SEC", "GDP", "FED",
    "USA", "RSS", "API", "PDF", "HTML", "CSS", "JS", "SQL", "HTTP",
    "TOP", "BEST", "BIG", "LOW", "HIGH", "NEXT", "LAST", "MOST", "SOME",
    "ANY", "MUCH", "MAY", "ITS", "OWN", "ALSO", "BACK", "BEEN", "CALL",
    "COME", "EACH", "EVEN", "FIND", "FROM", "GIVE", "GOOD", "HAVE", "HERE",
    "INTO", "JUST", "KNOW", "LIKE", "LONG", "LOOK", "MAKE", "MANY", "MUST",
    "OVER", "SUCH", "TAKE", "THAN", "THAT", "THEM", "THEN", "THEY", "THIS",
    "VERY", "WANT", "WELL", "WENT", "WERE", "WHAT", "WHEN", "WITH", "YEAR",
    "YOUR", "HALF", "KEEP", "BAIT", "BEAR", "BULL", "BETS", "CASH",
    "DEBT", "EARN", "FALL", "FUND", "GAIN", "GROW", "HOLD", "HUGE",
    "jobs", "loss", "miss", "more", "most", "open", "peak", "plan", "play",
    "rate", "rall", "risk", "sale", "sell", "soar", "surge", "test",
    "than", "they", "this", "wall", "what", "will", "with", "year",
    "YOUR", "YORK", "YIELDS",
    "SAYS", "SAID", "SET", "END", "HIT", "TOP", "DAY", "BIG",
}

KNOWN_TICKERS = {
    "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "NVDA", "META", "TSLA", "BRK",
    "UNH", "JNJ", "V", "XOM", "JPM", "PG", "MA", "HD", "CVX", "MRK", "ABBV",
    "LLY", "PEP", "KO", "COST", "AVGO", "WMT", "MCD", "CSCO", "ACN", "TMO",
    "ABT", "DHR", "NEE", "LIN", "PM", "TXN", "UPS", "RTX", "LOW", "ORCL",
    "INTC", "AMD", "NFLX", "DIS", "BA", "NKE", "PYPL", "SQ", "SNAP",
    "PLTR", "SOFI", "RIVN", "LCID", "COIN", "HOOD", "RBLX", "ARKK",
    "SPY", "QQQ", "DIA", "IWM", "VOO", "VTI",
    "BTC", "ETH", "SOL", "DOGE", "ADA", "XRP",
}


def _extract_tickers(text):
    candidates = TICKER_PATTERN.findall(text)
    found = set()
    for c in candidates:
        if c in KNOWN_TICKERS:
            found.add(c)
        elif c not in NON_TICKERS and len(c) >= 2:
            found.add(c)
    return list(found)


def _parse_date(entry):
    for field in ("published", "updated", "created"):
        raw = entry.get(field) or entry.get(f"{field}_parsed")
        if raw and isinstance(raw, str):
            try:
                return dateparser.parse(raw)
            except (ValueError, TypeError):
                continue
    return datetime.utcnow()


def scrape_rss_feeds(tickers=None):
    articles = []
    feeds_to_fetch = []

    if tickers:
        for ticker in tickers:
            feeds_to_fetch.append(("Yahoo Finance", RSS_FEEDS["Yahoo Finance"] % ticker))
            feeds_to_fetch.append(("Google News Finance", RSS_FEEDS["Google News Finance"] % ticker))

    feeds_to_fetch.extend([
        ("MarketWatch", RSS_FEEDS["MarketWatch"]),
        ("Investing.com", RSS_FEEDS["Investing.com"]),
    ])

    for source_name, url in feeds_to_fetch:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:25]:
                title = entry.get("title", "").strip()
                link = entry.get("link", "").strip()
                summary = entry.get("summary", "")
                if summary:
                    summary = BeautifulSoup(summary, "html.parser").get_text(strip=True)

                if not title or not link:
                    continue

                existing = Article.query.filter_by(url=link).first()
                if existing:
                    continue

                combined_text = f"{title} {summary}"
                extracted_tickers = _extract_tickers(combined_text)

                article = Article(
                    title=title[:500],
                    summary=summary[:2000] if summary else None,
                    url=link[:1000],
                    source=source_name,
                    tickers=",".join(extracted_tickers[:10]) if extracted_tickers else None,
                    published_at=_parse_date(entry),
                )
                db.session.add(article)
                articles.append(article)
                logger.info(f"New article: {title[:80]}... [{source_name}]")

        except Exception as e:
            logger.error(f"Error scraping {source_name} ({url}): {e}")

    if articles:
        db.session.commit()
        logger.info(f"Scraped {len(articles)} new articles")

    return articles


def scrape_html_headlines():
    articles = []
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    for site in NEWS_WEBSITES:
        try:
            resp = requests.get(site["url"], headers=headers, timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            for card in soup.find_all(class_=re.compile(r"Card|headline|story", re.I))[:15]:
                a_tag = card.find("a", href=True)
                if not a_tag:
                    continue

                title = a_tag.get_text(strip=True)
                href = a_tag["href"]
                if not href.startswith("http"):
                    href = site["url"].rstrip("/") + href

                if not title or len(title) < 10:
                    continue

                existing = Article.query.filter_by(url=href).first()
                if existing:
                    continue

                extracted_tickers = _extract_tickers(title)
                article = Article(
                    title=title[:500],
                    summary=None,
                    url=href[:1000],
                    source=site["name"],
                    tickers=",".join(extracted_tickers[:10]) if extracted_tickers else None,
                    published_at=datetime.utcnow(),
                )
                db.session.add(article)
                articles.append(article)

        except Exception as e:
            logger.error(f"Error scraping HTML from {site['name']}: {e}")

    if articles:
        db.session.commit()
        logger.info(f"Scraped {len(articles)} HTML articles")

    return articles
