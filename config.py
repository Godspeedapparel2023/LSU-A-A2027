
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    value = os.getenv(name)
    return default if value is None else value.lower() in {
        "1", "true", "yes", "on"
    }


class Config:

    SECRET_KEY = os.getenv(
        "SECRET_KEY",
        "development-only-change-me"
    )

    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "sqlite:///aa2027.db"
    )

    # Normalize PostgreSQL URLs for SQLAlchemy.
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace(
            "postgres://",
            "postgresql://",
            1
        )

    SQLALCHEMY_DATABASE_URI = DATABASE_URL

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Database connection settings.
    if DATABASE_URL.startswith(("postgresql://", "postgresql+")):

        SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "pool_recycle": 300,
            "pool_timeout": 30,
            "pool_size": 5,
            "max_overflow": 5,
            "connect_args": {
                "connect_timeout": 10,
                "sslmode": "require"
            }
        }

    else:
        SQLALCHEMY_ENGINE_OPTIONS = {}

    MAX_CONTENT_LENGTH = (
        int(os.getenv("MAX_CONTENT_LENGTH_MB", "8"))
        * 1024 * 1024
    )

    MAIL_SERVER = os.getenv(
        "MAIL_SERVER",
        "smtp.gmail.com"
    )

    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))

    MAIL_USE_TLS = env_bool("MAIL_USE_TLS", True)

    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER")

    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")
