from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """App settings, read from environment variables or backend/.env."""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    data_dir: Path = BACKEND_DIR / "data"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    currency: str = "USD"

    default_customer_name: str = "Alex"
    default_customer_email: str = "alex@example.com"

    # Chat engine: "agents" = AutoGen multi-agent team (needs OPENAI_API_KEY),
    # "rules" = offline keyword router, "auto" = agents when a key is set, else rules.
    chat_engine: Literal["auto", "agents", "rules"] = "auto"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    openai_base_url: str = ""  # optional: Azure/OpenAI-compatible gateway
    chat_history_turns: int = 10  # user+assistant pairs kept per conversation

    # FAQ RAG: "openai" embeddings (text-embedding-3-small) or an offline "hash" embedder;
    # "auto" = openai when OPENAI_API_KEY is set.
    rag_embeddings: Literal["auto", "openai", "hash"] = "auto"
    openai_embedding_model: str = "text-embedding-3-small"

    gmail_user: str = ""
    gmail_app_password: str = ""
    support_inbox: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_data_dir(self) -> Path:
        d = self.data_dir
        return d if d.is_absolute() else (BACKEND_DIR / d).resolve()

    @property
    def orders_path(self) -> Path:
        return self.resolved_data_dir / "orders.xlsx"

    @property
    def cart_path(self) -> Path:
        return self.resolved_data_dir / "cart.xlsx"

    @property
    def escalations_path(self) -> Path:
        return self.resolved_data_dir / "escalations.xlsx"

    @property
    def faqs_dir(self) -> Path:
        return self.resolved_data_dir / "faqs"

    @property
    def use_agents(self) -> bool:
        return self.chat_engine == "agents" or (self.chat_engine == "auto" and bool(self.openai_api_key))

    @property
    def vector_db_dir(self) -> Path:
        return self.resolved_data_dir / "vector_db"

    @property
    def learned_faqs_path(self) -> Path:
        return self.faqs_dir / "learned_faq.md"

    @property
    def gmail_enabled(self) -> bool:
        return bool(self.gmail_user and self.gmail_app_password)


@lru_cache
def get_settings() -> Settings:
    return Settings()
