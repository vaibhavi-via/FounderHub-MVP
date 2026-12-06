from pathlib import Path
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = Field(default='', min_length=1)
    database_url_unpooled: str = ''
    pilot_invite_only: bool = False
    pilot_invite_code: str = ''
    ai_daily_user_limit: int = Field(default=3, ge=1, le=100)
    ai_daily_global_limit: int = Field(default=40, ge=1, le=1000)
    ai_global_per_minute_limit: int = Field(default=2, ge=1, le=30)
    ai_max_completion_tokens: int = Field(default=800, ge=128, le=4096)
    groq_api_key: str = ''
    groq_model: str = 'openai/gpt-oss-20b'
    ai_demo_mode: bool = False
    patent_ai_enabled: bool = False
    bigquery_project_id: str = ''
    bigquery_location: str = 'US'
    bigquery_sandbox_confirmed: bool = False
    bigquery_max_bytes_billed: int = Field(
        default=300_000_000_000,
        ge=1,
        le=300_000_000_000,
    )
    smtp_host: str = ''
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ''
    smtp_password: str = ''
    smtp_from_email: str = ''
    smtp_use_ssl: bool = False
    frontend_url: str = 'http://localhost:5173'
    secret_key: str = Field(default='', min_length=32)
    cors_origins: str = 'http://localhost:5173'

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        origins = [origin.strip() for origin in value.split(",") if origin.strip()]
        if not origins or "*" in origins:
            raise ValueError("CORS_ORIGINS must list explicit frontend origins; wildcards are not allowed.")
        return ",".join(origins)

    @model_validator(mode="after")
    def validate_pilot_invite_settings(self):
        if self.pilot_invite_only and len(self.pilot_invite_code.strip()) < 32:
            raise ValueError(
                "PILOT_INVITE_CODE must contain at least 32 characters when "
                "PILOT_INVITE_ONLY=true."
            )
        return self

    model_config = SettingsConfigDict(
        env_file=(
            Path(__file__).resolve().parents[2] / '.env',
            Path(__file__).resolve().parents[3] / '.env.local',
        ),
        extra='ignore',
        validate_default=True,
    )


settings = Settings()
