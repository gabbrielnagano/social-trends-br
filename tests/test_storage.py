from datetime import datetime

from social_trends.models import Post
from social_trends.storage import Storage


def _post(uri, text, minute):
    return Post(uri=uri, text=text, langs=("pt",), seen_at=datetime(2026, 12, 1, 12, minute))


def test_salva_conta_e_apaga(tmp_path):
    with Storage(tmp_path / "teste.duckdb") as storage:
        storage.save_posts(
            [
                _post("at://a/1", "Final do #Brasileirão hoje", 5),
                _post("at://a/2", "Ninguém fala de outra coisa: final do brasileirão", 10),
                _post("at://a/2", "duplicado deve ser ignorado", 10),
                _post("at://a/3", "Chuva forte em Campinas", 40),
            ]
        )

        totals = storage.post_totals(bucket_minutes=30)
        assert totals["total"].tolist() == [2, 1]

        counts = storage.term_counts(bucket_minutes=30)
        final = counts[counts["term"] == "final"]
        assert final["n"].tolist() == [2]

        storage.delete_posts(["at://a/1"])
        assert storage.stats()["posts"] == 2
        assert "#brasileirão" not in storage.term_counts(30)["term"].tolist()

        exemplos = storage.sample_posts("campinas")
        assert exemplos["text"].tolist() == ["Chuva forte em Campinas"]
