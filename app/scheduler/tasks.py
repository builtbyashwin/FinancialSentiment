import logging
from datetime import datetime, timezone, timedelta

from app import db
from app.models import SentimentScore, AggregatedSentiment, Prediction

logger = logging.getLogger(__name__)

WINDOWS = [15, 60, 240, 1440]


def _utcnow_naive():
    return datetime.utcnow()


def compute_aggregations():
    now = _utcnow_naive()

    for window in WINDOWS:
        since = now - timedelta(minutes=window)

        scores = SentimentScore.query.filter(
            SentimentScore.created_at >= since
        ).all()

        if not scores:
            continue

        overall_stats = _compute_stats(scores)
        agg = AggregatedSentiment(
            ticker=None,
            window_minutes=window,
            **overall_stats,
        )
        db.session.add(agg)

        ticker_groups = {}
        for s in scores:
            if s.ticker:
                ticker_groups.setdefault(s.ticker, []).append(s)

        for ticker, ticker_scores in ticker_groups.items():
            stats = _compute_stats(ticker_scores)
            agg = AggregatedSentiment(
                ticker=ticker,
                window_minutes=window,
                **stats,
            )
            db.session.add(agg)

    db.session.commit()
    logger.info("Aggregated sentiments computed")


def _compute_stats(scores):
    n = len(scores)
    avg_compound = sum(s.compound for s in scores) / n
    avg_positive = sum(s.positive for s in scores) / n
    avg_negative = sum(s.negative for s in scores) / n
    bullish = sum(1 for s in scores if s.label == "bullish")
    bearish = sum(1 for s in scores if s.label == "bearish")

    return {
        "avg_compound": avg_compound,
        "avg_positive": avg_positive,
        "avg_negative": avg_negative,
        "article_count": n,
        "bullish_pct": (bullish / n) * 100,
        "bearish_pct": (bearish / n) * 100,
    }


def generate_predictions():
    now = _utcnow_naive()
    windows_to_check = [60, 240, 1440]

    ticker_groups = {}
    for w in windows_to_check:
        since = now - timedelta(minutes=w)
        scores = SentimentScore.query.filter(
            SentimentScore.created_at >= since
        ).all()

        for s in scores:
            if s.ticker:
                ticker_groups.setdefault(s.ticker, []).append(s)

    for ticker, scores in ticker_groups.items():
        prediction = _predict_for_ticker(ticker, scores, now)
        if prediction:
            db.session.add(prediction)

    all_scores = SentimentScore.query.filter(
        SentimentScore.created_at >= now - timedelta(hours=24)
    ).all()
    if all_scores:
        prediction = _predict_for_ticker(None, all_scores, now)
        if prediction:
            db.session.add(prediction)

    db.session.commit()
    logger.info("Predictions generated")


def _predict_for_ticker(ticker, scores, now):
    if len(scores) < 3:
        return None

    cutoff = now - timedelta(hours=1)
    recent_window = [s for s in scores if s.created_at >= cutoff]
    older_window = [s for s in scores if s.created_at < cutoff]

    recent_avg = sum(s.compound for s in recent_window) / len(recent_window) if recent_window else 0
    older_avg = sum(s.compound for s in older_window) / len(older_window) if older_window else 0

    momentum = recent_avg - older_avg
    base_sentiment = sum(s.compound for s in scores) / len(scores)
    weighted = (base_sentiment * 0.6) + (momentum * 0.4)

    if weighted > 0.05:
        direction = "bullish"
        confidence = min(0.95, 0.5 + abs(weighted) * 2)
    elif weighted < -0.05:
        direction = "bearish"
        confidence = min(0.95, 0.5 + abs(weighted) * 2)
    else:
        direction = "neutral"
        confidence = max(0.3, 0.6 - abs(weighted) * 2)

    parts = []
    if momentum > 0.02:
        parts.append("positive momentum in recent headlines")
    elif momentum < -0.02:
        parts.append("negative momentum in recent headlines")

    if base_sentiment > 0.1:
        parts.append("overall bullish sentiment across coverage")
    elif base_sentiment < -0.1:
        parts.append("overall bearish sentiment across coverage")

    if len(recent_window) > len(older_window):
        parts.append("increasing news volume")

    rationale = "; ".join(parts) if parts else "mixed signals with no clear trend"

    return Prediction(
        ticker=ticker,
        predicted_direction=direction,
        confidence=confidence,
        based_on_articles=len(scores),
        based_on_window_minutes=1440,
        rationale=rationale,
    )
