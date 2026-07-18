from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request

from app import db
from app.models import Article, SentimentScore, AggregatedSentiment, Prediction
from app.sentiment.analyzer import analyze_single

api_bp = Blueprint("api", __name__)


@api_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "timestamp": datetime.utcnow().isoformat()})


@api_bp.route("/news", methods=["GET"])
def get_news():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    source = request.args.get("source")
    ticker = request.args.get("ticker")

    query = Article.query.order_by(Article.scraped_at.desc())

    if source:
        query = query.filter(Article.source == source)
    if ticker:
        query = query.filter(Article.tickers.like(f"%{ticker}%"))

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        "articles": [a.to_dict() for a in pagination.items],
        "total": pagination.total,
        "page": page,
        "pages": pagination.pages,
    })


@api_bp.route("/sentiment/latest", methods=["GET"])
def get_latest_sentiment():
    ticker = request.args.get("ticker")
    window = request.args.get("window", 60, type=int)

    query = AggregatedSentiment.query.filter_by(
        window_minutes=window
    ).order_by(AggregatedSentiment.computed_at.desc())

    if ticker:
        query = query.filter_by(ticker=ticker.upper())
    else:
        query = query.filter_by(ticker=None)

    latest = query.first()

    if not latest:
        return jsonify({
            "message": "No aggregated sentiment data available yet",
            "ticker": ticker,
            "window_minutes": window,
        }), 404

    return jsonify(latest.to_dict())


@api_bp.route("/sentiment/history", methods=["GET"])
def get_sentiment_history():
    ticker = request.args.get("ticker")
    window = request.args.get("window", 60, type=int)
    limit = request.args.get("limit", 50, type=int)

    query = AggregatedSentiment.query.filter_by(window_minutes=window)

    if ticker:
        query = query.filter_by(ticker=ticker.upper())
    else:
        query = query.filter_by(ticker=None)

    records = query.order_by(
        AggregatedSentiment.computed_at.desc()
    ).limit(limit).all()

    return jsonify({
        "history": [r.to_dict() for r in records],
        "ticker": ticker,
        "window_minutes": window,
    })


@api_bp.route("/sentiment/analyze", methods=["POST"])
def analyze_text_endpoint():
    data = request.get_json()
    if not data or "text" not in data:
        return jsonify({"error": "Missing 'text' in request body"}), 400

    text = data["text"]
    ticker = data.get("ticker")

    result = analyze_single(text, ticker)
    return jsonify(result)


@api_bp.route("/sentiment/by-ticker", methods=["GET"])
def get_sentiment_by_ticker():
    window = request.args.get("window", 60, type=int)
    limit = request.args.get("limit", 50, type=int)

    tickers_data = (
        db.session.query(
            SentimentScore.ticker,
            db.func.avg(SentimentScore.compound).label("avg_compound"),
            db.func.count(SentimentScore.id).label("count"),
        )
        .filter(
            SentimentScore.ticker.isnot(None),
            SentimentScore.created_at
            >= datetime.utcnow() - timedelta(minutes=window),
        )
        .group_by(SentimentScore.ticker)
        .order_by(db.func.count(SentimentScore.id).desc())
        .limit(limit)
        .all()
    )

    results = []
    for ticker, avg_compound, count in tickers_data:
        if avg_compound is not None:
            label = "bullish" if avg_compound > 0.05 else (
                "bearish" if avg_compound < -0.05 else "neutral"
            )
            results.append({
                "ticker": ticker,
                "avg_compound": round(float(avg_compound), 4),
                "article_count": count,
                "label": label,
            })

    return jsonify({"tickers": results, "window_minutes": window})


@api_bp.route("/predictions", methods=["GET"])
def get_predictions():
    ticker = request.args.get("ticker")
    limit = request.args.get("limit", 20, type=int)

    query = Prediction.query

    if ticker:
        query = query.filter_by(ticker=ticker.upper())

    preds = query.order_by(Prediction.created_at.desc()).limit(limit).all()

    return jsonify({"predictions": [p.to_dict() for p in preds]})


@api_bp.route("/predictions/latest", methods=["GET"])
def get_latest_predictions():
    ticker = request.args.get("ticker")

    if ticker:
        pred = Prediction.query.filter_by(
            ticker=ticker.upper()
        ).order_by(Prediction.created_at.desc()).first()
    else:
        pred = Prediction.query.filter_by(
            ticker=None
        ).order_by(Prediction.created_at.desc()).first()

    if not pred:
        return jsonify({"message": "No predictions available yet"}), 404

    return jsonify(pred.to_dict())


@api_bp.route("/stats", methods=["GET"])
def get_stats():
    total_articles = Article.query.count()
    total_analyzed = SentimentScore.query.count()
    total_predictions = Prediction.query.count()
    sources = (
        db.session.query(Article.source, db.func.count(Article.id))
        .group_by(Article.source)
        .all()
    )
    recent_sentiment = (
        db.session.query(db.func.avg(SentimentScore.compound))
        .filter(
            SentimentScore.created_at
            >= datetime.utcnow() - timedelta(hours=24)
        )
        .scalar()
    )

    return jsonify({
        "total_articles": total_articles,
        "total_analyzed": total_analyzed,
        "total_predictions": total_predictions,
        "sources": {src: cnt for src, cnt in sources},
        "avg_sentiment_24h": round(float(recent_sentiment), 4) if recent_sentiment else None,
    })


@api_bp.route("/scrape/trigger", methods=["POST"])
def trigger_scrape():
    from app.scraper.news_scraper import scrape_rss_feeds, scrape_html_headlines
    from app.sentiment.analyzer import analyze_pending_articles
    from app.scheduler.tasks import compute_aggregations, generate_predictions

    new_articles = scrape_rss_feeds()
    scrape_html_headlines()
    analyzed = analyze_pending_articles()
    if analyzed > 0:
        compute_aggregations()
        generate_predictions()

    return jsonify({
        "message": "Scrape cycle completed",
        "new_articles": len(new_articles),
        "analyzed": analyzed,
    })
