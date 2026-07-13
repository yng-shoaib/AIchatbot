"""
config.py
---------
Central configuration for the Flask application.
All secrets and environment-dependent values are loaded from environment
variables (via a .env file in development) rather than being hard-coded.
"""

import os
from dotenv import load_dotenv

# Load variables from a .env file (if present) into the environment
load_dotenv()

basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    # --- Core Flask settings ---
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-this")
    DEBUG = os.environ.get("FLASK_DEBUG", "True").lower() in ("1", "true", "yes")

    # --- Database ---
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(basedir, "database.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- AI provider settings ---
    AI_PROVIDER = os.environ.get("AI_PROVIDER", "openai").lower()
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

    # --- Chat behaviour ---
    MAX_MESSAGE_LENGTH = 4000          # characters allowed per user message
    MAX_CONTEXT_MESSAGES = 20          # how many past messages to send as context

    # --- File uploads ---
    UPLOAD_FOLDER = os.path.join(basedir, "static", "uploads")
    EXPORT_FOLDER = os.path.join(basedir, "static", "exports")
    ALLOWED_EXTENSIONS = {"txt", "md", "csv", "log"}
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB max upload size
