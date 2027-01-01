from __future__ import annotations

from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_env: str = "development"
    app_secret: str = "changeme-super-secret-key"

    # MongoDB
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "automata_tg"

    # Telegram
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = ""
    telegram_mini_app_url: str = ""
    telegram_support_username: str = "automata_support"
    telegram_announce_channel: str = "https://t.me/automata_tg"
    bachs_api_key: str = ""
    bachs_api_base_url: str = "https://sandbox-api.bachs.io"
    bachs_webhook_secret: str = ""
    starter_telegram_ids: str = ""
    pro_telegram_ids: str = ""
    agency_telegram_ids: str = ""
    admin_telegram_id: str = ""
    admin_telegram_ids: str = ""

    # Gemini AI
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    test_generation_allowance: int = 3
    style_analysis_allowance: int = 3
    usage_credit_pack_size: int = 5
    usage_credit_pack_price_stars: int = 150

    # Social links
    social_twitter: str = "https://twitter.com/automatatg"
    social_instagram: str = "https://instagram.com/automatatg"
    social_tiktok: str = "https://tiktok.com/@automatatg"
    social_website: str = "https://automatatg.com"

    # CORS
    cors_origins: str = "*"

    @property
    def cors_origins_list(self) -> list[str]:
        if self.cors_origins == "*":
            return ["*"]
        return [o.strip() for o in self.cors_origins.split(",")]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def telegram_plan_access(self) -> dict[int, str]:
        """Map configured Telegram user IDs to their complimentary plan."""
        access: dict[int, str] = {}
        for plan_id, configured_ids in (
            ("starter", self.starter_telegram_ids),
            ("pro", self.pro_telegram_ids),
            ("agency", self.agency_telegram_ids),
        ):
            for value in configured_ids.split(","):
                value = value.strip()
                if not value:
                    continue
                if not value.isdecimal() or int(value) <= 0:
                    raise ValueError(f"Invalid Telegram user ID in {plan_id.upper()}_TELEGRAM_IDS: {value}")
                telegram_id = int(value)
                existing_plan = access.get(telegram_id)
                if existing_plan and existing_plan != plan_id:
                    raise ValueError(f"Telegram user ID {telegram_id} is configured for multiple plans")
                access[telegram_id] = plan_id
        return access

    @property
    def admin_ids(self) -> set[int]:
        """Parse configured admin Telegram user IDs from environment settings."""
        ids: set[int] = set()
        for raw_value in (self.admin_telegram_id, self.admin_telegram_ids):
            for value in raw_value.split(","):
                cleaned = value.strip()
                if not cleaned:
                    continue
                if not cleaned.isdecimal() or int(cleaned) <= 0:
                    raise ValueError(f"Invalid Telegram user ID in ADMIN_TELEGRAM_ID(S): {cleaned}")
                ids.add(int(cleaned))
        return ids


settings = Settings()
