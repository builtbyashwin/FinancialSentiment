from datetime import datetime
from app import db


class Article(db.Model):
    __tablename__ = "articles"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(500), nullable=False)
    summary = db.Column(db.Text, nullable=True)
    url = db.Column(db.String(1000), unique=True, nullable=False)
    source = db.Column(db.String(100), nullable=False)
    tickers = db.Column(db.String(200), nullable=True)
    published_at = db.Column(db.DateTime, nullable=True)
    scraped_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.utcnow()
    )

    sentiment = db.relationship(
        "SentimentScore", backref="article", uselist=False, cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "summary": self.summary,
            "url": self.url,
            "source": self.source,
            "tickers": self.tickers.split(",") if self.tickers else [],
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "scraped_at": self.scraped_at.isoformat(),
            "sentiment": self.sentiment.to_dict() if self.sentiment else None,
        }


class SentimentScore(db.Model):
    __tablename__ = "sentiment_scores"

    id = db.Column(db.Integer, primary_key=True)
    article_id = db.Column(
        db.Integer, db.ForeignKey("articles.id"), unique=True, nullable=False
    )
    compound = db.Column(db.Float, nullable=False)
    positive = db.Column(db.Float, nullable=False)
    negative = db.Column(db.Float, nullable=False)
    neutral = db.Column(db.Float, nullable=False)
    label = db.Column(db.String(20), nullable=False)
    ticker = db.Column(db.String(10), nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.utcnow()
    )

    def to_dict(self):
        return {
            "compound": round(self.compound, 4),
            "positive": round(self.positive, 4),
            "negative": round(self.negative, 4),
            "neutral": round(self.neutral, 4),
            "label": self.label,
            "ticker": self.ticker,
            "created_at": self.created_at.isoformat(),
        }


class AggregatedSentiment(db.Model):
    __tablename__ = "aggregated_sentiments"

    id = db.Column(db.Integer, primary_key=True)
    ticker = db.Column(db.String(10), nullable=True)
    window_minutes = db.Column(db.Integer, nullable=False)
    avg_compound = db.Column(db.Float, nullable=False)
    avg_positive = db.Column(db.Float, nullable=False)
    avg_negative = db.Column(db.Float, nullable=False)
    article_count = db.Column(db.Integer, nullable=False)
    bullish_pct = db.Column(db.Float, nullable=False)
    bearish_pct = db.Column(db.Float, nullable=False)
    computed_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.utcnow()
    )

    def to_dict(self):
        return {
            "ticker": self.ticker,
            "window_minutes": self.window_minutes,
            "avg_compound": round(self.avg_compound, 4),
            "avg_positive": round(self.avg_positive, 4),
            "avg_negative": round(self.avg_negative, 4),
            "article_count": self.article_count,
            "bullish_pct": round(self.bullish_pct, 2),
            "bearish_pct": round(self.bearish_pct, 2),
            "computed_at": self.computed_at.isoformat(),
        }


class Prediction(db.Model):
    __tablename__ = "predictions"

    id = db.Column(db.Integer, primary_key=True)
    ticker = db.Column(db.String(10), nullable=True)
    predicted_direction = db.Column(db.String(10), nullable=False)
    confidence = db.Column(db.Float, nullable=False)
    based_on_articles = db.Column(db.Integer, nullable=False)
    based_on_window_minutes = db.Column(db.Integer, nullable=False)
    rationale = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.utcnow()
    )

    def to_dict(self):
        return {
            "ticker": self.ticker,
            "predicted_direction": self.predicted_direction,
            "confidence": round(self.confidence, 4),
            "based_on_articles": self.based_on_articles,
            "based_on_window_minutes": self.based_on_window_minutes,
            "rationale": self.rationale,
            "created_at": self.created_at.isoformat(),
        }
