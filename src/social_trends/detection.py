"""Detecção de tendências: quais termos estão crescendo acima do normal.

Ideia central: um termo está "em alta" quando a fração de posts que o mencionam
na janela atual fica muito acima do histórico do próprio termo. Usamos taxas
(menções por mil posts), e não contagens brutas, para que o volume da coleta
(que varia com horário e amostragem) não crie falsos picos.

A comparação usa um z-score robusto (mediana e MAD), menos sensível a picos
antigos do que média e desvio-padrão. Para termos sem histórico (MAD = 0),
o desvio tem um piso de Poisson, para que 3 menções inéditas não virem um
"pico" infinito.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MAD_TO_SIGMA = 1.4826  # converte MAD em desvio-padrão sob normalidade

RESULT_COLUMNS = ["term", "count", "rate", "baseline", "score", "velocity", "acceleration"]


def _rates(counts: pd.DataFrame, totals: pd.Series, buckets: pd.Index, terms) -> pd.DataFrame:
    """Matriz janela × termo com menções por mil posts (zero onde o termo não apareceu)."""
    subset = counts[counts["bucket"].isin(buckets) & counts["term"].isin(terms)]
    matrix = subset.pivot_table(
        index="bucket", columns="term", values="n", aggfunc="sum", fill_value=0
    ).reindex(index=buckets, columns=list(terms), fill_value=0)
    return matrix.div(totals.loc[buckets], axis=0) * 1000


def detect_trends(
    counts: pd.DataFrame,
    totals: pd.DataFrame,
    *,
    at: pd.Timestamp | None = None,
    history_buckets: int = 24,
    min_count: int = 5,
    top_k: int = 20,
) -> pd.DataFrame:
    """Ranqueia os termos que mais cresceram na janela ``at`` (padrão: a mais recente).

    Args:
        counts: colunas ``bucket, term, n`` (posts que mencionam o termo por janela).
        totals: colunas ``bucket, total`` (posts coletados por janela).
        at: janela analisada; precisa existir em ``totals``.
        history_buckets: quantas janelas anteriores formam a linha de base.
        min_count: menções mínimas na janela analisada para o termo ser considerado.
        top_k: quantos termos devolver.

    Returns:
        DataFrame com ``term, count, rate, baseline, score, velocity, acceleration``,
        ordenado por ``score``. ``rate`` e ``baseline`` estão em menções por mil posts;
        ``velocity`` e ``acceleration`` são a 1ª e a 2ª diferença da taxa.
        Janelas sem coleta são ignoradas (comparamos só janelas amostradas).
    """
    if counts.empty or totals.empty:
        return pd.DataFrame(columns=RESULT_COLUMNS)

    totals_s = totals.set_index("bucket")["total"].sort_index()
    current = totals_s.index[-1] if at is None else at
    pos = totals_s.index.get_loc(current)
    window = totals_s.index[max(0, pos - history_buckets) : pos + 1]
    history = window[:-1]

    current_counts = counts[counts["bucket"] == current].set_index("term")["n"]
    candidates = current_counts[current_counts >= min_count].index
    if candidates.empty:
        return pd.DataFrame(columns=RESULT_COLUMNS)

    rates = _rates(counts, totals_s, window, candidates)
    current_rate = rates.loc[current]

    if len(history) > 0:
        baseline = rates.loc[history].median()
        mad = (rates.loc[history] - baseline).abs().median()
    else:
        baseline = pd.Series(0.0, index=candidates)
        mad = pd.Series(0.0, index=candidates)

    total_now = float(totals_s.loc[current])
    expected_count = baseline * total_now / 1000
    poisson_sigma = np.sqrt(np.maximum(expected_count, 1.0)) / total_now * 1000
    sigma = np.maximum(MAD_TO_SIGMA * mad, poisson_sigma)

    velocity = rates.diff()
    acceleration = velocity.diff()

    result = pd.DataFrame(
        {
            "term": candidates,
            "count": current_counts.loc[candidates].to_numpy(),
            "rate": current_rate.to_numpy(),
            "baseline": baseline.to_numpy(),
            "score": ((current_rate - baseline) / sigma).to_numpy(),
            "velocity": velocity.loc[current].to_numpy(),
            "acceleration": acceleration.loc[current].to_numpy(),
        }
    )
    result = result[result["score"] > 0]
    return result.sort_values("score", ascending=False).head(top_k).reset_index(drop=True)


def term_rates(counts: pd.DataFrame, totals: pd.DataFrame, term: str) -> pd.DataFrame:
    """Série temporal de um termo em menções por mil posts. Colunas: bucket, rate."""
    totals_s = totals.set_index("bucket")["total"].sort_index()
    rates = _rates(counts, totals_s, totals_s.index, [term])[term]
    return rates.rename("rate").rename_axis("bucket").reset_index()
