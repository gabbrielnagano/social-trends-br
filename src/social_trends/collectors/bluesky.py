"""Coletor de posts do Bluesky via Jetstream (firehose público em JSON, sem autenticação).

Uso:
    social-trends-collect --minutos 5
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
from collections.abc import AsyncIterator, Iterable
from datetime import UTC, datetime
from urllib.parse import urlencode

import websockets
from websockets.exceptions import WebSocketException

from ..config import Settings, get_settings
from ..models import Deletion, Post
from ..storage import Storage

POST_COLLECTION = "app.bsky.feed.post"

log = logging.getLogger(__name__)


def build_url(base_url: str, cursor: int | None = None) -> str:
    """Monta a URL do Jetstream pedindo só posts; o cursor retoma de onde parou."""
    params: list[tuple[str, str]] = [("wantedCollections", POST_COLLECTION)]
    if cursor is not None:
        params.append(("cursor", str(cursor)))
    return f"{base_url}?{urlencode(params)}"


def _matches_language(langs: Iterable[str], languages: Iterable[str]) -> bool:
    wanted = {lang.lower() for lang in languages}
    if not wanted:
        return True
    return any(lang.split("-")[0].lower() in wanted for lang in langs)


def _time_us_to_datetime(time_us: int) -> datetime:
    return datetime.fromtimestamp(time_us / 1_000_000, tz=UTC).replace(tzinfo=None)


def parse_event(event: dict, languages: Iterable[str]) -> Post | Deletion | None:
    """Converte um evento do Jetstream em Post, Deletion ou None (evento irrelevante)."""
    if event.get("kind") != "commit":
        return None
    commit = event.get("commit") or {}
    if commit.get("collection") != POST_COLLECTION:
        return None

    uri = f"at://{event.get('did')}/{POST_COLLECTION}/{commit.get('rkey')}"
    operation = commit.get("operation")
    if operation == "delete":
        return Deletion(uri=uri)
    if operation != "create":
        return None

    record = commit.get("record") or {}
    langs = tuple(record.get("langs") or ())
    if not _matches_language(langs, languages):
        return None
    text = (record.get("text") or "").strip()
    if not text or "time_us" not in event:
        return None

    return Post(uri=uri, text=text, langs=langs, seen_at=_time_us_to_datetime(event["time_us"]))


async def stream_events(base_url: str, *, max_retries: int = 5) -> AsyncIterator[dict]:
    """Lê eventos do Jetstream, reconectando com backoff e retomando pelo cursor."""
    cursor: int | None = None
    failures = 0
    while True:
        try:
            async with websockets.connect(
                build_url(base_url, cursor), max_size=2**20, open_timeout=20
            ) as ws:
                failures = 0
                async for raw in ws:
                    try:
                        event = json.loads(raw)
                    except json.JSONDecodeError:
                        log.debug("Evento ignorado: JSON inválido")
                        continue
                    cursor = event.get("time_us", cursor)
                    yield event
        except (WebSocketException, OSError, TimeoutError) as exc:
            failures += 1
            if failures > max_retries:
                raise
            delay = min(2**failures, 30)
            log.warning("Conexão com o Jetstream falhou (%s). Tentando de novo em %ss.", exc, delay)
            await asyncio.sleep(delay)


async def collect(
    duration_s: float, *, settings: Settings | None = None, flush_every: int = 500
) -> dict[str, int]:
    """Coleta posts por ``duration_s`` segundos e grava no DuckDB em lotes."""
    settings = settings or get_settings()
    stats = {"posts": 0, "deletions": 0}
    posts: list[Post] = []
    deletions: list[Deletion] = []

    with Storage(settings.db_path) as storage:

        def flush() -> None:
            storage.save_posts(posts)
            storage.delete_posts(d.uri for d in deletions)
            stats["posts"] += len(posts)
            stats["deletions"] += len(deletions)
            posts.clear()
            deletions.clear()

        try:
            async with asyncio.timeout(duration_s):
                async for event in stream_events(settings.jetstream_url):
                    item = parse_event(event, settings.languages)
                    if isinstance(item, Post):
                        posts.append(item)
                    elif isinstance(item, Deletion):
                        deletions.append(item)
                    if len(posts) + len(deletions) >= flush_every:
                        flush()
        except TimeoutError:
            pass  # fim normal: acabou o tempo de coleta
        finally:
            flush()

    return stats


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Coleta posts do Bluesky (filtrados por idioma) e grava no DuckDB."
    )
    parser.add_argument(
        "--minutos", type=float, default=5.0, help="Duração da coleta em minutos (padrão: 5)."
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log.info("Coletando por %.1f minuto(s)...", args.minutos)
    stats = asyncio.run(collect(args.minutos * 60))
    log.info(
        "Coleta concluída: %d posts salvos, %d eventos de exclusão processados.",
        stats["posts"],
        stats["deletions"],
    )


if __name__ == "__main__":
    main()
