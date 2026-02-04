"""配置管理"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


class Settings:
    """应用配置"""

    @property
    def OPENAI_API_KEY(self) -> str:
        return os.getenv("OPENAI_API_KEY", "")

    @property
    def OPENAI_BASE_URL(self) -> str:
        return os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")

    @property
    def MODEL_NAME(self) -> str:
        return os.getenv("MODEL_NAME", "gpt-3.5-turbo")

    @property
    def HOST(self) -> str:
        return os.getenv("HOST", "0.0.0.0")

    @property
    def PORT(self) -> int:
        return int(os.getenv("PORT", "8000"))

    @property
    def APP_DB_URL(self) -> str:
        default_db_path = Path(__file__).resolve().parents[1] / "data" / "app.sqlite3"
        default_url = f"sqlite+pysqlite:///{default_db_path.as_posix()}"
        return os.getenv("APP_DB_URL", default_url)

    @property
    def JWT_SECRET_KEY(self) -> str:
        return os.getenv("JWT_SECRET_KEY", "dev-secret-change-me")

    @property
    def JWT_ALGORITHM(self) -> str:
        return os.getenv("JWT_ALGORITHM", "HS256")

    @property
    def ACCESS_TOKEN_EXPIRE_MINUTES(self) -> int:
        return int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))


settings = Settings()
