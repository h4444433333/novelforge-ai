import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import Settings


def test_settings_use_loopback_defaults_for_local_services():
    settings = Settings(_env_file=None, DASHSCOPE_API_KEY="test-key")

    assert settings.BACKEND_HOST == "127.0.0.1"
    assert settings.BACKEND_PORT == 8000
    assert settings.FRONTEND_HOST == "127.0.0.1"
    assert settings.FRONTEND_PORT == 3000
    assert settings.cors_allow_origins == [
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ]


def test_settings_parse_cors_allow_origins_from_csv():
    settings = Settings(
        _env_file=None,
        DASHSCOPE_API_KEY="test-key",
        CORS_ALLOW_ORIGINS=" https://app.example.com/ , http://localhost:3000 , https://app.example.com ",
    )

    assert settings.cors_allow_origins == [
        "https://app.example.com",
        "http://localhost:3000",
    ]
