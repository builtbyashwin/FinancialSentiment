import logging
from nltk.sentiment.vader import SentimentIntensityAnalyzer

from app import db
from app.models import Article, SentimentScore

logger = logging.getLogger(__name__)

sia = SentimentIntensityAnalyzer()

BULLISH_KEYWORDS = {
    "surge", "soar", "rally", "gain", "rise", "jump", "bull", "upgrade",
    "beat", "exceed", "record", "high", "boom", "growth", "profit", "outperform",
    "buy", "strong", "positive", "recovery", "momentum", "breakout",
}
BEARISH_KEYWORDS = {
    "crash", "plunge", "drop", "fall", "decline", "loss", "bear", "downgrade",
    "miss", "recession", "slump", "sell", "weak", "negative", "fear", "risk",
    "warning", "default", "bankrupt", "collapse", "downturn", "correction",
}


def _classify(compound):
    if compound >= 0.05:
        return "bullish"
    elif compound <= -0.05:
        return "bearish"
    return "neutral"


def analyze_text(text):
    scores = sia.polarity_scores(text)
    label = _classify(scores["compound"])

    extra_boost = 0.0
    lower_text = text.lower()
    for kw in BULLISH_KEYWORDS:
        if kw in lower_text:
            extra_boost += 0.03
    for kw in BEARISH_KEYWORDS:
        if kw in lower_text:
            extra_boost -= 0.03

    adjusted = max(-1.0, min(1.0, scores["compound"] + extra_boost))
    return {
        "compound": adjusted,
        "positive": scores["pos"],
        "negative": scores["neg"],
        "neutral": scores["neu"],
        "label": _classify(adjusted),
    }


def analyze_pending_articles():
    pending = (
        db.session.query(Article)
        .outerjoin(SentimentScore, Article.id == SentimentScore.article_id)
        .filter(SentimentScore.id.is_(None))
        .all()
    )

    if not pending:
        logger.info("No pending articles to analyze")
        return 0

    count = 0
    for article in pending:
        text = f"{article.title}. {article.summary or ''}"
        result = analyze_text(text)

        tickers = article.tickers.split(",") if article.tickers else [None]
        primary_ticker = tickers[0] if tickers else None

        score = SentimentScore(
            article_id=article.id,
            compound=result["compound"],
            positive=result["positive"],
            negative=result["negative"],
            neutral=result["neutral"],
            label=result["label"],
            ticker=primary_ticker,
        )
        db.session.add(score)
        count += 1

    db.session.commit()
    logger.info(f"Analyzed {count} articles")
    return count


def analyze_single(text, ticker=None):
    result = analyze_text(text)
    return {**result, "ticker": ticker}
