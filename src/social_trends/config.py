"""Configurações do projeto, lidas de variáveis de ambiente (ou de um arquivo .env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_DB_PATH = "data/social_trends.duckdb"
DEFAULT_JETSTREAM_URL = "wss://jetstream2.us-east.bsky.network/subscribe"
DEFAULT_LANGUAGES = "pt"


@dataclass(frozen=True)
class Settings:
    db_path: Path
    jetstream_url: str
    languages: tuple[str, ...]


def get_settings() -> Settings:
    """Monta as configurações a partir do ambiente, com valores padrão razoáveis."""
    load_dotenv()
    languages = tuple(
        lang.strip().lower()
        for lang in os.getenv("LANGUAGES", DEFAULT_LANGUAGES).split(",")
        if lang.strip()
    )
    return Settings(
        db_path=Path(os.getenv("DB_PATH", DEFAULT_DB_PATH)),
        jetstream_url=os.getenv("JETSTREAM_URL", DEFAULT_JETSTREAM_URL),
        languages=languages,
    )
