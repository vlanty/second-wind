"""Bot settings from the environment, checked once at startup.

A bad value stops the start with a message that names the variable but never shows the value:
several of them are secrets.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, field_validator

from secondwind.adapters.llm import VENDORS, vendor_list


class ConfigError(RuntimeError):
    pass


class BotConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore", populate_by_name=True)

    telegram_bot_token: SecretStr = Field(alias="TELEGRAM_BOT_TOKEN", min_length=1)
    telegram_webhook_secret: SecretStr = Field(SecretStr(""), alias="TELEGRAM_WEBHOOK_SECRET")
    platform: Literal["gcp", "vps"] = Field("gcp", alias="PLATFORM")
    bot_mode: Literal["webhook", "polling"] = Field("webhook", alias="BOT_MODE")   # polling: no domain or open port
    gcp_project: str = Field("", alias="GCP_PROJECT")                # PLATFORM=gcp
    bq_dataset: str = Field("", alias="BQ_DATASET")                  # PLATFORM=gcp
    database_url: SecretStr = Field(SecretStr(""), alias="DATABASE_URL")   # PLATFORM=vps
    tenancy: Literal["solo"] = Field("solo", alias="TENANCY")      # "multi" is planned (tenancy.py)
    telegram_chat_id: str = Field("", alias="TELEGRAM_CHAT_ID", pattern=r"^(-?\d+)?$")
    owner_user_id: str = Field("", alias="OWNER_USER_ID")
    model_calls_per_hour: int = Field(20, alias="MODEL_CALLS_PER_HOUR", ge=1, le=1000)
    daily_budget_usd: float = Field(1.0, alias="DAILY_BUDGET_USD", gt=0, le=1000)
    bot_language: Literal["ru", "en"] | None = Field(None, alias="BOT_LANGUAGE")
    data_sources: list[str] = Field(default_factory=list, alias="DATA_SOURCES")
    llm_vendors: list[str] = Field(default_factory=lambda: vendor_list(""), alias="LLM_VENDORS")
    gemini_api_key: SecretStr = Field(SecretStr(""), alias="GEMINI_API_KEY")       # Gemini on a server
    gemini_location: Literal["eu", "us", "global"] | None = Field(None, alias="GEMINI_LOCATION")  # Gemini in Google Cloud

    @field_validator("*", mode="before")
    @classmethod
    def _strip(cls, v, info):
        """Surrounding spaces off; an empty optional value is its default (a server passes every setting,
        empty when `.env` does not set it)."""
        if not isinstance(v, str):
            return v
        v = v.strip()
        if v == "" and info.field_name not in ("tenancy", "bot_language", "platform", "bot_mode", "llm_vendors"):
            field = cls.model_fields[info.field_name]
            if not field.is_required():
                return field.get_default(call_default_factory=True)
        return v

    @field_validator("tenancy", "bot_language", "platform", "bot_mode", "gemini_location", mode="before")
    @classmethod
    def _empty_is_default(cls, v, info):
        return {"tenancy": "solo", "platform": "gcp", "bot_mode": "webhook"}.get(info.field_name) if v == "" else v

    @field_validator("data_sources", mode="before")
    @classmethod
    def _split(cls, v):
        return [s.strip() for s in v.split(",") if s.strip()] if isinstance(v, str) else v

    @field_validator("llm_vendors", mode="before")
    @classmethod
    def _vendors(cls, v):
        return vendor_list(v) if isinstance(v, str) else v

    @field_validator("llm_vendors")
    @classmethod
    def _known_vendors(cls, v):
        if len(set(v)) != len(v) or not set(v) <= set(VENDORS):
            raise ValueError(f"a comma list of different values from: {', '.join(VENDORS)}")
        return v

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "BotConfig":
        names = {f.alias for f in cls.model_fields.values() if f.alias}
        try:
            config = cls.model_validate({k: v for k, v in env.items() if k in names})
        except ValidationError as e:
            problems = sorted({f"{err['loc'][0]}: {err['msg']}" for err in e.errors(include_input=False)})
            raise ConfigError("invalid bot settings: " + "; ".join(problems)) from None
        needed = {"gcp": {"GCP_PROJECT": config.gcp_project, "BQ_DATASET": config.bq_dataset},
                  "vps": {"DATABASE_URL": config.database_url.get_secret_value()}}[config.platform]
        if "gemini" in config.llm_vendors and not config.gemini_api_key.get_secret_value():
            # A server reaches Gemini with a key; Google Cloud through Vertex AI in the install's location.
            needed |= ({"GEMINI_API_KEY": ""} if config.platform == "vps"
                       else {"GEMINI_LOCATION": config.gemini_location or ""})
        missing = sorted(name for name, value in needed.items() if not value)
        if missing:
            raise ConfigError("invalid bot settings: " + "; ".join(
                f"{name}: required with PLATFORM={config.platform}" for name in missing))
        return config
