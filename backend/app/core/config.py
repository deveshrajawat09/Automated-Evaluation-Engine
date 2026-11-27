from dataclasses import dataclass
from os import getenv
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


@dataclass(frozen=True)
class Settings:
    app_name: str = "HackEval AI API"
    environment: str = getenv("APP_ENV", "development").lower()
    api_prefix: str = "/api"
    jwt_secret: str = getenv("JWT_SECRET", "change-me-in-production")
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_hours: int = 12
    remembered_refresh_token_days: int = 30
    portal_access_password: str = getenv("PORTAL_ACCESS_PASSWORD", "")
    allowed_origins: tuple[str, ...] = tuple(
        value.strip() for value in getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174").split(",")
    )
    upload_dir: str = getenv("UPLOAD_DIR", str(Path(__file__).resolve().parents[2] / "uploads"))
    github_token: str = getenv("GITHUB_TOKEN", "")
    frontend_url: str = getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
    smtp_host: str = getenv("SMTP_HOST", "")
    smtp_port: int = int(getenv("SMTP_PORT", "587"))
    smtp_username: str = getenv("SMTP_USERNAME", "")
    smtp_password: str = getenv("SMTP_PASSWORD", "")
    smtp_from: str = getenv("SMTP_FROM", "")

    def validate(self) -> None:
        if self.environment in {"production", "staging"} and (
            not self.jwt_secret or self.jwt_secret == "change-me-in-production"
        ):
            raise RuntimeError("JWT_SECRET must be configured outside development")
        if self.environment in {"production", "staging"} and len(self.jwt_secret) < 32:
            raise RuntimeError("JWT_SECRET must be at least 32 characters outside development")
        if self.environment in {"production", "staging"} and len(self.portal_access_password) < 16:
            raise RuntimeError("PORTAL_ACCESS_PASSWORD must be at least 16 characters outside development")
        if self.environment in {"production", "staging"} and (not self.smtp_host or not self.smtp_from):
            raise RuntimeError("SMTP_HOST and SMTP_FROM must be configured for password recovery")
        if not self.allowed_origins or any(not origin for origin in self.allowed_origins):
            raise RuntimeError("ALLOWED_ORIGINS must contain at least one valid origin")


settings = Settings()
