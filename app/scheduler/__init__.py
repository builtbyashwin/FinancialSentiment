import logging
from apscheduler.schedulers.background import BackgroundScheduler
from app import scheduler

logger = logging.getLogger(__name__)


def schedule_scraping(app):
    interval = app.config.get("SCRAPER_INTERVAL_MINUTES", 15)

    if scheduler.running:
        return

    def _run_scrape_and_analyze():
        with app.app_context():
            from app.scraper.news_scraper import scrape_rss_feeds, scrape_html_headlines
            from app.sentiment.analyzer import analyze_pending_articles
            from app.scheduler.tasks import compute_aggregations, generate_predictions

            try:
                logger.info("Starting scheduled scrape cycle...")
                new_articles = scrape_rss_feeds()
                scrape_html_headlines()
                analyzed = analyze_pending_articles()
                if analyzed > 0:
                    compute_aggregations()
                    generate_predictions()
                logger.info(
                    f"Scrape cycle complete: {len(new_articles)} new articles, "
                    f"{analyzed} analyzed"
                )
            except Exception as e:
                logger.error(f"Scrape cycle failed: {e}")

    scheduler.add_job(
        _run_scrape_and_analyze,
        "interval",
        minutes=interval,
        id="scrape_and_analyze",
        replace_existing=True,
        next_run_time=None,
    )
    scheduler.start()
    logger.info(f"Scheduled scraping every {interval} minutes")
