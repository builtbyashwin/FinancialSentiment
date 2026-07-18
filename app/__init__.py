import os
import nltk
from dotenv import load_dotenv
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from apscheduler.schedulers.background import BackgroundScheduler

load_dotenv()

db = SQLAlchemy()
cors = CORS()
scheduler = BackgroundScheduler()


def create_app():
    app = Flask(__name__)

    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
        "DATABASE_URL", "sqlite:///sentiment_tracker.db"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-prod")
    app.config["SCRAPER_INTERVAL_MINUTES"] = int(os.environ.get("SCRAPER_INTERVAL", 15))

    db.init_app(app)
    cors.init_app(app)

    nltk.download("vader_lexicon", quiet=True)
    nltk.download("punkt", quiet=True)

    from app.api.routes import api_bp
    app.register_blueprint(api_bp, url_prefix="/api")

    from app.main import main_bp
    app.register_blueprint(main_bp)

    with app.app_context():
        db.create_all()
        from app.scheduler import schedule_scraping
        schedule_scraping(app)

    return app
