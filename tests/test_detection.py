import pandas as pd

from social_trends.detection import RESULT_COLUMNS, detect_trends, term_rates


def _bucket(i):
    return pd.Timestamp("2026-12-01 00:00") + pd.Timedelta(hours=i)


def _dados(n_buckets=24, spike_at_end=True):
    """'futebol' fica estável; 'enchente' é rara e explode na última janela."""
    counts, totals = [], []
    for i in range(n_buckets):
        last = i == n_buckets - 1
        totals.append({"bucket": _bucket(i), "total": 1000})
        counts.append({"bucket": _bucket(i), "term": "futebol", "n": 20 + (i % 3)})
        spike = 40 if last and spike_at_end else 1
        counts.append({"bucket": _bucket(i), "term": "enchente", "n": spike})
    return pd.DataFrame(counts), pd.DataFrame(totals)


def test_termo_com_pico_fica_em_primeiro():
    counts, totals = _dados()
    trends = detect_trends(counts, totals, min_count=5)
    assert trends.iloc[0]["term"] == "enchente"
    assert trends.iloc[0]["score"] > 5
    assert trends.iloc[0]["velocity"] > 0


def test_termo_estavel_nao_tem_score_alto():
    counts, totals = _dados(spike_at_end=False)
    trends = detect_trends(counts, totals, min_count=5)
    assert (trends["score"] < 3).all()


def test_min_count_filtra_termos_raros():
    counts, totals = _dados()
    trends = detect_trends(counts, totals, min_count=50)
    assert trends.empty
    assert list(trends.columns) == RESULT_COLUMNS


def test_volume_de_coleta_nao_cria_pico():
    """Coletar o dobro de posts (com as mesmas proporções) não deve virar tendência."""
    counts, totals = _dados(spike_at_end=False)
    last = totals["bucket"].max()
    totals.loc[totals["bucket"] == last, "total"] *= 2
    counts.loc[counts["bucket"] == last, "n"] *= 2
    trends = detect_trends(counts, totals, min_count=5)
    assert (trends["score"] < 3).all()


def test_funciona_sem_historico_e_sem_dados():
    counts, totals = _dados(n_buckets=1)
    trends = detect_trends(counts, totals, min_count=5)
    assert set(trends["term"]) == {"futebol", "enchente"}
    assert detect_trends(pd.DataFrame(), pd.DataFrame()).empty


def test_term_rates_preenche_janelas_sem_mencao():
    counts, totals = _dados(n_buckets=3)
    counts = counts[~((counts["term"] == "enchente") & (counts["bucket"] == _bucket(1)))]
    series = term_rates(counts, totals, "enchente")
    assert series["rate"].tolist() == [1.0, 0.0, 40.0]
