import os
import secrets  # noqa: F401  (kept for generating SECRET_KEY values in a shell)

import stripe
from pydantic import AnyHttpUrl, EmailStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=True)

    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str
    # 60 minutes * 24 hours * 8 days = 8 days
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8
    SERVER_NAME: str | None = None
    # Defaults to https://SERVER_NAME
    SERVER_HOST: str | None = None

    # BACKEND_CORS_ORIGINS is a JSON-formatted list of origins
    # e.g: '["http://localhost", "http://localhost:4200", "http://localhost:3000"]'
    BACKEND_CORS_ORIGINS: list[AnyHttpUrl] = []

    PROJECT_NAME: str | None = "No Cookie Analytics"
    SENTRY_DSN: str | None = None

    @field_validator(
        "SENTRY_DSN", "SMTP_HOST", "SMTP_PORT", "EMAILS_FROM_EMAIL", mode="before"
    )
    @classmethod
    def blank_is_none(cls, v):
        return None if v == "" else v

    POSTGRES_SERVER: str | None = None
    POSTGRES_USER: str | None = None
    POSTGRES_PASSWORD: str | None = None
    POSTGRES_DB: str | None = None
    # Defaults to postgresql://POSTGRES_USER:POSTGRES_PASSWORD@POSTGRES_SERVER/POSTGRES_DB
    DATABASE_URL: str | None = None

    SMTP_TLS: bool = True
    SMTP_PORT: int | None = None
    SMTP_HOST: str | None = None
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    EMAILS_FROM_EMAIL: EmailStr | None = None
    # Defaults to PROJECT_NAME
    EMAILS_FROM_NAME: str | None = None

    EMAIL_RESET_TOKEN_EXPIRE_HOURS: int = 48
    EMAIL_TEMPLATES_DIR: str = "/app/app/email-templates/compiled"
    # Always derived: True when SMTP_HOST, SMTP_PORT and EMAILS_FROM_EMAIL are set
    EMAILS_ENABLED: bool = False

    EMAIL_TEST_USER: EmailStr = "test@example.com"
    FIRST_SUPERUSER: EmailStr
    FIRST_SUPERUSER_PASSWORD: str
    USERS_OPEN_REGISTRATION: bool = True

    MMDB_PATH: str = "data/db-ip-country.mmdb"

    TRIAL_PERIOD_DAYS: int = 30

    STRIPE_API_KEY: str | None = None
    STRIPE_WEBHOOK_SECRET: str | None = None

    # Minutes elapsed between two subsequent visits by the same user before it will be considered a new session
    SESSION_TIMEOUT_MINUTES: int = 5

    # Accounts and domains are not deleted immediately, but after a period of few days, just in case
    SOFT_DELETE_DURATION_DAYS: int = 14

    USE_TIMESCALEDB: bool | None = False

    @model_validator(mode="after")
    def derive_settings(self) -> Settings:
        if not self.SERVER_HOST and self.SERVER_NAME:
            self.SERVER_HOST = f"https://{self.SERVER_NAME}"
        if self.DATABASE_URL:
            if self.DATABASE_URL.startswith("postgres://"):
                self.DATABASE_URL = self.DATABASE_URL.replace(
                    "postgres://", "postgresql://", 1
                )
        else:
            if not (
                self.POSTGRES_USER
                or self.POSTGRES_PASSWORD
                or self.POSTGRES_SERVER
                or self.POSTGRES_DB
            ):
                raise ValueError("Set DATABASE_URL or the POSTGRES_* settings")
            auth = self.POSTGRES_USER or ""
            if self.POSTGRES_PASSWORD:
                auth += f":{self.POSTGRES_PASSWORD}"
            self.DATABASE_URL = f"postgresql://{auth}@{self.POSTGRES_SERVER or ''}/{self.POSTGRES_DB or ''}"
        if not self.EMAILS_FROM_NAME:
            self.EMAILS_FROM_NAME = self.PROJECT_NAME
        self.EMAILS_ENABLED = bool(
            self.SMTP_HOST and self.SMTP_PORT and self.EMAILS_FROM_EMAIL
        )
        return self


override_settings = {}
if "POSTGRES_DB" in os.environ:
    # Pydantic settings order is env followed by .env file
    # In this case we override it so we can use a different db name in tests
    override_settings = {"POSTGRES_DB": os.environ["POSTGRES_DB"]}

settings = Settings(**override_settings)  # type: ignore[arg-type]

if settings.STRIPE_API_KEY:
    stripe.api_key = settings.STRIPE_API_KEY
