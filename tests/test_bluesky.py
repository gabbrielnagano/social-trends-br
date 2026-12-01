from datetime import datetime

from social_trends.collectors.bluesky import build_url, parse_event
from social_trends.models import Deletion, Post

TIME_US = 1_764_590_400_000_000  # 2025-12-01 12:00:00 UTC


def _create_event(text="Bom dia, Brasil!", langs=("pt",), collection="app.bsky.feed.post"):
    return {
        "did": "did:plc:abc123",
        "time_us": TIME_US,
        "kind": "commit",
        "commit": {
            "rev": "3l3qo2vuowo2b",
            "operation": "create",
            "collection": collection,
            "rkey": "3l3qo2vutsw2b",
            "record": {
                "$type": "app.bsky.feed.post",
                "text": text,
                "langs": list(langs),
                "createdAt": "2025-12-01T12:00:00.000Z",
            },
            "cid": "bafyrei...",
        },
    }


def test_converte_post_em_portugues():
    item = parse_event(_create_event(), ["pt"])
    assert isinstance(item, Post)
    assert item.uri == "at://did:plc:abc123/app.bsky.feed.post/3l3qo2vutsw2b"
    assert item.text == "Bom dia, Brasil!"
    assert item.seen_at == datetime(2025, 12, 1, 12, 0, 0)


def test_aceita_variante_regional_do_idioma():
    assert isinstance(parse_event(_create_event(langs=("pt-BR",)), ["pt"]), Post)


def test_descarta_outro_idioma_e_texto_vazio():
    assert parse_event(_create_event(langs=("en",)), ["pt"]) is None
    assert parse_event(_create_event(text="   "), ["pt"]) is None


def test_descarta_outras_colecoes_e_eventos_de_conta():
    assert parse_event(_create_event(collection="app.bsky.feed.like"), ["pt"]) is None
    assert parse_event({"kind": "identity", "did": "did:plc:abc123"}, ["pt"]) is None


def test_converte_exclusao():
    event = _create_event()
    event["commit"] = {"operation": "delete", "collection": "app.bsky.feed.post", "rkey": "xyz"}
    item = parse_event(event, ["pt"])
    assert item == Deletion(uri="at://did:plc:abc123/app.bsky.feed.post/xyz")


def test_url_com_cursor():
    url = build_url("wss://exemplo/subscribe", cursor=123)
    assert url == "wss://exemplo/subscribe?wantedCollections=app.bsky.feed.post&cursor=123"
