from flask import Blueprint, render_template, jsonify

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def dashboard():
    return render_template("dashboard.html")


@main_bp.route("/api", methods=["GET"])
def api_docs():
    endpoints = {
        "GET /api/health": "Health check",
        "GET /api/news": "List scraped articles (params: page, per_page, source, ticker)",
        "GET /api/sentiment/latest": "Latest aggregated sentiment (params: ticker, window)",
        "GET /api/sentiment/history": "Historical sentiment data (params: ticker, window, limit)",
        "GET /api/sentiment/by-ticker": "Sentiment breakdown by ticker (params: window, limit)",
        "POST /api/sentiment/analyze": "Analyze custom text (body: {text, ticker?})",
        "GET /api/predictions": "List predictions (params: ticker, limit)",
        "GET /api/predictions/latest": "Latest prediction (params: ticker)",
        "GET /api/stats": "System statistics",
        "POST /api/scrape/trigger": "Manually trigger a scrape cycle",
    }
    return jsonify({"endpoints": endpoints})
