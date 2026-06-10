from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _parse_csv_list(raw_value: str) -> list[str]:
    items: list[str] = []
    for part in str(raw_value or "").split(","):
        normalized = part.strip().rstrip("/")
        if normalized and normalized not in items:
            items.append(normalized)
    return items


class Settings(BaseSettings):
    DASHSCOPE_API_KEY: str
    DASHSCOPE_MODEL: str = "qwen3-max"
    DASHSCOPE_ENABLE_THINKING: bool = True
    WRITING_ENV: str = "prod"  # prod, test, dev
    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = 8000
    BACKEND_RELOAD: bool = True
    FRONTEND_HOST: str = "127.0.0.1"
    FRONTEND_PORT: int = 3000
    CORS_ALLOW_ORIGINS: str = "http://127.0.0.1:3000,http://localhost:3000"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def RUNTIME_DIR(self) -> Path:
        if self.WRITING_ENV == "test":
            return Path("runtime_test")
        return Path("runtime")

    @property
    def cors_allow_origins(self) -> list[str]:
        origins = _parse_csv_list(self.CORS_ALLOW_ORIGINS)
        if origins:
            return origins
        return [
            f"http://127.0.0.1:{self.FRONTEND_PORT}",
            f"http://localhost:{self.FRONTEND_PORT}",
        ]

settings = Settings()
