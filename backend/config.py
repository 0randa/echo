"""Application configuration loaded from environment variables."""

import logging

from pydantic_settings import BaseSettings


class Config(BaseSettings):
    # Stage 1: Local Ollama SLM for PII anonymisation
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen3.5:0.8b"

    # Stage 2: NanoGPT API (only ever receives post-anonymisation text)
    NANOGPT_API_KEY: str = ""
    NANOGPT_BASE_URL: str = "https://nano-gpt.com/api/v1"
    NANOGPT_MODEL: str = "qwen3.5-122b-a10b"

    # Stage 3: Elasticsearch vector & resolution indices (zero account linkage)
    ELASTIC_CLOUD_ID: str = ""
    ELASTIC_API_KEY: str = ""
    ELASTIC_HOST: str = "http://localhost:9200"
    ELASTIC_THOUGHTS_INDEX: str = "echo-thoughts"
    ELASTIC_RESOLUTIONS_INDEX: str = "echo-resolutions"

    # Auth & ownership database (email + bcrypt hash + message_id ownership links)
    DATABASE_URL: str = "postgresql://user:password@localhost:5432/echo"
    JWT_SECRET: str = "dev-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_DAYS: int = 7

    # Server, CORS & per-process rate limits
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://localhost",
        "capacitor://localhost",
        "http://localhost",
        "https://frontend-mauve-one-57.vercel.app",
    ]
    RATE_LIMIT_THOUGHTS_PER_HOUR: int = 10
    RATE_LIMIT_LOGIN_PER_15MIN: int = 5
    RATE_LIMIT_RESOLUTION_PER_HOUR: int = 5

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @property
    def use_elastic_cloud(self) -> bool:
        return bool(
            self.ELASTIC_CLOUD_ID
            and self.ELASTIC_API_KEY
            and not self.ELASTIC_CLOUD_ID.startswith("your-")
            and "..." not in self.ELASTIC_CLOUD_ID
        )

    def validate(self) -> list[str]:
        missing: list[str] = []
        if not self.NANOGPT_API_KEY:
            missing.append("NANOGPT_API_KEY")
        if self.JWT_SECRET == "dev-secret-key-change-in-production":
            logging.getLogger("echo").error(
                "JWT_SECRET is using the insecure default value; set JWT_SECRET in .env."
            )
            missing.append("JWT_SECRET")
        return missing


config = Config()
