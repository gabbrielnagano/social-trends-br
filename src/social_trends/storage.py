"""Armazenamento local em DuckDB: posts, termos extraídos e consultas agregadas."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd

from .models import Post
from .text import extract_terms

_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS posts (
        uri     TEXT PRIMARY KEY,
        seen_at TIMESTAMP NOT NULL,
        text    TEXT NOT NULL,
        langs   TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS post_terms (
        uri     TEXT NOT NULL,
        term    TEXT NOT NULL,
        seen_at TIMESTAMP NOT NULL,
        PRIMARY KEY (uri, term)
    )
    """,
)


class Storage:
    """Acesso ao banco DuckDB. Use como gerenciador de contexto: ``with Storage(path) as s:``."""

    def __init__(self, path: str | Path, *, read_only: bool = False) -> None:
        path = Path(path)
        if not read_only:
            path.parent.mkdir(parents=True, exist_ok=True)
        self._con = duckdb.connect(str(path), read_only=read_only)
        if not read_only:
            for statement in _SCHEMA:
                self._con.execute(statement)

    def __enter__(self) -> Storage:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        self._con.close()

    # ------------------------------------------------------------------ escrita

    def save_posts(self, posts: Iterable[Post]) -> int:
        """Grava posts e seus termos. Posts repetidos (mesma URI) são ignorados."""
        posts = list(posts)
        if not posts:
            return 0

        posts_df = pd.DataFrame(
            {
                "uri": [p.uri for p in posts],
                "seen_at": [p.seen_at for p in posts],
                "text": [p.text for p in posts],
                "langs": [",".join(p.langs) for p in posts],
            }
        )
        terms_df = pd.DataFrame(
            [(p.uri, term, p.seen_at) for p in posts for term in extract_terms(p.text)],
            columns=["uri", "term", "seen_at"],
        )

        self._con.begin()
        try:
            self._con.register("_new_posts", posts_df)
            self._con.execute("INSERT OR IGNORE INTO posts SELECT * FROM _new_posts")
            if not terms_df.empty:
                self._con.register("_new_terms", terms_df)
                self._con.execute("INSERT OR IGNORE INTO post_terms SELECT * FROM _new_terms")
            self._con.commit()
        except Exception:
            self._con.rollback()
            raise
        finally:
            self._con.unregister("_new_posts")
            if not terms_df.empty:
                self._con.unregister("_new_terms")
        return len(posts)

    def delete_posts(self, uris: Iterable[str]) -> None:
        """Remove posts apagados na origem (e os termos ligados a eles)."""
        uris = list(uris)
        if not uris:
            return
        self._con.register("_deleted", pd.DataFrame({"uri": uris}))
        try:
            self._con.execute("DELETE FROM post_terms WHERE uri IN (SELECT uri FROM _deleted)")
            self._con.execute("DELETE FROM posts WHERE uri IN (SELECT uri FROM _deleted)")
        finally:
            self._con.unregister("_deleted")

    # ------------------------------------------------------------------ leitura

    def post_totals(self, bucket_minutes: int, since: datetime | None = None) -> pd.DataFrame:
        """Total de posts por janela de tempo. Colunas: bucket, total."""
        return self._con.execute(
            """
            SELECT time_bucket(to_minutes(CAST(? AS BIGINT)), seen_at) AS bucket,
                   count(*) AS total
            FROM posts
            WHERE ? IS NULL OR seen_at >= ?
            GROUP BY bucket
            ORDER BY bucket
            """,
            [bucket_minutes, since, since],
        ).df()

    def term_counts(self, bucket_minutes: int, since: datetime | None = None) -> pd.DataFrame:
        """Quantos posts mencionam cada termo, por janela de tempo. Colunas: bucket, term, n."""
        return self._con.execute(
            """
            SELECT time_bucket(to_minutes(CAST(? AS BIGINT)), seen_at) AS bucket,
                   term,
                   count(*) AS n
            FROM post_terms
            WHERE ? IS NULL OR seen_at >= ?
            GROUP BY bucket, term
            ORDER BY bucket, term
            """,
            [bucket_minutes, since, since],
        ).df()

    def sample_posts(self, term: str, limit: int = 5) -> pd.DataFrame:
        """Posts mais recentes que mencionam um termo. Colunas: seen_at, text."""
        return self._con.execute(
            """
            SELECT p.seen_at, p.text
            FROM post_terms t
            JOIN posts p USING (uri)
            WHERE t.term = ?
            ORDER BY p.seen_at DESC
            LIMIT ?
            """,
            [term, limit],
        ).df()

    def stats(self) -> dict[str, object]:
        """Resumo do que já foi coletado."""
        posts, first_seen, last_seen = self._con.execute(
            "SELECT count(*), min(seen_at), max(seen_at) FROM posts"
        ).fetchone()
        return {"posts": posts, "first_seen": first_seen, "last_seen": last_seen}
