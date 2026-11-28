import os
from datetime import timedelta

from dotenv import load_dotenv
from sqlalchemy.engine import URL

# Load environment variables from the project root
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "onegov-ph-development-key")

    # Database Configuration
    DATABASE_MODE = os.getenv("DATABASE_MODE", "local").strip().lower()

    DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

    if DATABASE_URL:
        SQLALCHEMY_DATABASE_URI = DATABASE_URL

    elif DATABASE_MODE == "cloud":
        db_query = {
            "ssl_verify_cert": "true",
            "ssl_verify_identity": "true",
        }

        db_ssl_ca = os.getenv("DB_SSL_CA", "").strip()

        if db_ssl_ca:
            db_query["ssl_ca"] = db_ssl_ca

        SQLALCHEMY_DATABASE_URI = URL.create(
            drivername="mysql+pymysql",
            username=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            host=os.getenv("DB_HOST"),
            port=int(os.getenv("DB_PORT", "4000")),
            database=os.getenv("DB_NAME", "onegov_ph"),
            query=db_query,
        )

    else:
        SQLALCHEMY_DATABASE_URI = URL.create(
            drivername="mysql+pymysql",
            username=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            database=os.getenv("DB_NAME", "onegov_ph"),
        )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MAX_CONTENT_LENGTH = 16 * 1024 * 1024

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    SESSION_REFRESH_EACH_REQUEST = True

    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "0") == "1"

    # Maya Checkout — sandbox only
    MAYA_ENVIRONMENT = os.getenv("MAYA_ENVIRONMENT", "sandbox").strip().lower()
    MAYA_PUBLIC_KEY = os.getenv("MAYA_PUBLIC_KEY", "").strip()
    MAYA_SECRET_KEY = os.getenv("MAYA_SECRET_KEY", "").strip()
    MAYA_API_URL = os.getenv(
        "MAYA_API_URL",
        "https://pg-sandbox.paymaya.com"
    ).strip().rstrip("/")
    MAYA_WEBHOOK_BASE_URL = os.getenv("MAYA_WEBHOOK_BASE_URL", "").strip().rstrip("/")
    MAYA_PUBLIC_BASE_URL = os.getenv("MAYA_PUBLIC_BASE_URL", "").strip().rstrip("/")

    OSRM_API = os.getenv("OSRM_API", "").strip().rstrip("/")
    NOMINATIM_API = os.getenv("NOMINATIM_API", "").strip().rstrip("/")

    # Brevo transactional email (OTP)
    BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
    BREVO_API_URL = os.getenv(
        "BREVO_API_URL",
        "https://api.brevo.com/v3/smtp/email"
    ).strip()
    BREVO_SENDER_EMAIL = os.getenv(
        "BREVO_SENDER_EMAIL",
        "no-reply@onegovph.local"
    ).strip()
    BREVO_SENDER_NAME = os.getenv("BREVO_SENDER_NAME", "OneGov PH").strip()
    BREVO_SMTP_LOGIN = os.getenv("BREVO_SMTP_LOGIN", "").strip()
    BREVO_SMTP_SERVER = os.getenv(
        "BREVO_SMTP_SERVER",
        "smtp-relay.brevo.com"
    ).strip()
    BREVO_SMTP_PORT = int(os.getenv("BREVO_SMTP_PORT", "587") or 587)

    OTP_EXPIRY_MINUTES = int(os.getenv("OTP_EXPIRY_MINUTES", "5") or 5)
    OTP_MAX_ATTEMPTS = int(os.getenv("OTP_MAX_ATTEMPTS", "5") or 5)
    OTP_RESEND_COOLDOWN_SECONDS = int(
        os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60") or 60
    )

    # Gemini AI Chatbot
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()