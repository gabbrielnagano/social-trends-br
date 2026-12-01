"""Dashboard do Radar de Tendências BR.

Rode com:  streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# Permite rodar sem instalar o pacote (ex.: Streamlit Community Cloud).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from social_trends.config import get_settings  # noqa: E402
from social_trends.detection import detect_trends, term_rates  # noqa: E402
from social_trends.storage import Storage  # noqa: E402

LOCAL_TZ = "America/Sao_Paulo"


def to_local(ts) -> pd.Timestamp:
    """Converte um horário UTC (sem fuso) para o horário de Brasília."""
    return pd.Timestamp(ts).tz_localize("UTC").tz_convert(LOCAL_TZ)


@st.cache_data(ttl=300, show_spinner="Carregando dados...")
def load_data(db_path: str, bucket_minutes: int):
    with Storage(db_path, read_only=True) as storage:
        return (
            storage.term_counts(bucket_minutes),
            storage.post_totals(bucket_minutes),
            storage.stats(),
        )


@st.cache_data(ttl=300)
def load_examples(db_path: str, term: str) -> pd.DataFrame:
    with Storage(db_path, read_only=True) as storage:
        return storage.sample_posts(term, limit=5)


st.set_page_config(page_title="Radar de Tendências BR", page_icon="📈", layout="wide")
st.title("📈 Radar de Tendências BR")
st.caption(
    "Termos e hashtags que estão crescendo acima do normal em posts públicos "
    "em português no Bluesky."
)

settings = get_settings()
if not settings.db_path.exists():
    st.info(
        "Nenhum dado coletado ainda. Rode `social-trends-collect --minutos 5` "
        "algumas vezes (de preferência em horários diferentes) e recarregue a página."
    )
    st.stop()

with st.sidebar:
    st.header("Parâmetros")
    bucket_minutes = st.selectbox(
        "Tamanho da janela", [15, 30, 60], index=2, format_func=lambda m: f"{m} min"
    )
    history_buckets = st.slider("Janelas de histórico (linha de base)", 3, 96, 24)
    min_count = st.slider("Mínimo de menções na janela atual", 2, 50, 5)

counts, totals, stats = load_data(str(settings.db_path), bucket_minutes)
if totals.empty:
    st.info("O banco existe, mas ainda não tem posts. Rode o coletor e recarregue.")
    st.stop()

current_bucket = totals["bucket"].max()
col1, col2, col3 = st.columns(3)
col1.metric("Posts coletados", f"{stats['posts']:,}".replace(",", "."))
col2.metric("Janelas com dados", len(totals))
col3.metric("Última coleta", to_local(stats["last_seen"]).strftime("%d/%m %H:%M"))

st.subheader(f"Em alta na janela de {to_local(current_bucket).strftime('%d/%m às %H:%M')}")
if len(totals) < 3:
    st.warning(
        "Ainda há pouco histórico, então os resultados são instáveis. "
        "Colete em mais horários para a linha de base ficar confiável."
    )

trends = detect_trends(
    counts, totals, history_buckets=history_buckets, min_count=min_count, top_k=25
)
if trends.empty:
    st.write("Nenhum termo fora do normal nesta janela com os parâmetros atuais.")
    st.stop()

st.dataframe(
    trends,
    hide_index=True,
    column_config={
        "term": st.column_config.TextColumn("Termo"),
        "count": st.column_config.NumberColumn("Menções", help="Posts que citam o termo"),
        "rate": st.column_config.NumberColumn(
            "Taxa (‰)", format="%.2f", help="Menções por mil posts na janela"
        ),
        "baseline": st.column_config.NumberColumn(
            "Normal (‰)", format="%.2f", help="Mediana da taxa no histórico"
        ),
        "score": st.column_config.ProgressColumn(
            "Score",
            format="%.1f",
            min_value=0,
            max_value=float(trends["score"].max()),
            help="Quantos desvios (robustos) acima do normal",
        ),
        "velocity": st.column_config.NumberColumn("Velocidade", format="%+.2f"),
        "acceleration": st.column_config.NumberColumn("Aceleração", format="%+.2f"),
    },
)

term = st.selectbox("Ver a evolução de um termo", trends["term"])
series = term_rates(counts, totals, term)
series["bucket"] = series["bucket"].map(to_local)
st.markdown(f"**Menções de “{term}” por mil posts**")
st.line_chart(series, x="bucket", y="rate", x_label="Horário", y_label="Menções por mil posts")

examples = load_examples(str(settings.db_path), term)
if not examples.empty:
    st.markdown("**Posts recentes com o termo**")
    for row in examples.itertuples():
        with st.container(border=True):
            # st.text exibe o post como texto puro: nada de HTML/Markdown vindo de terceiros.
            st.text(row.text)
            st.caption(f"{to_local(row.seen_at):%d/%m %H:%M}")
