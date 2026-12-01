"""Estruturas de dados compartilhadas entre coletores e armazenamento."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Post:
    """Um post público coletado de uma rede social."""

    uri: str
    text: str
    langs: tuple[str, ...]
    seen_at: datetime  # momento em que a rede indexou o post (UTC, sem fuso)


@dataclass(frozen=True, slots=True)
class Deletion:
    """Aviso de que um post foi apagado na origem e deve ser removido daqui também."""

    uri: str
