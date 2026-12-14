from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "dev"  # dev | test | prod
    database_url: str
    cors_origins: str = "http://localhost:3000,http://localhost:3001"

    jwt_secret_key: str = "dev-only-change-me-in-prod-32-bytes-minimum"
    jwt_access_ttl_minutes: int = 15
    jwt_refresh_ttl_days: int = 7

    cookie_secure: bool | None = None
    cookie_samesite: str = "lax"
    cookie_domain: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.env == "prod"

    def model_post_init(self, __context) -> None:
        if self.env == "prod" and self.jwt_secret_key == "dev-only-change-me-in-prod-32-bytes-minimum":
            raise ValueError("JWT_SECRET_KEY must be set to a strong secret in prod")


@lru_cache
def get_settings() -> Settings:
    return Settings()
