# 📈 Radar de Tendências BR (`social-trends-br`)

Detecta em quase tempo real os **termos e hashtags que estão crescendo acima do normal** em posts públicos em português nas redes sociais. Os dados vêm do Bluesky, via firehose aberto, e o resultado aparece num dashboard em Streamlit.

> **Status:** v0.1 (em desenvolvimento). Já funcionam a coleta, a detecção estatística e o dashboard. Os próximos passos estão no [roadmap](#roadmap).

## Por que este projeto

Listas de "trending topics" mostram **o que tem mais volume**, não **o que está fora do normal**. Este radar compara a fatia de posts que citam cada termo com o **histórico do próprio termo**. Assim, um assunto pequeno que de repente explode aparece antes de um assunto grande e estável.

## Como funciona

```mermaid
flowchart LR
    A[Bluesky Jetstream<br/>firehose público] -->|posts em PT| B[Coletor<br/>Python/asyncio]
    B --> C[(DuckDB<br/>posts + termos)]
    C --> D[Detecção<br/>z-score robusto]
    D --> E[Dashboard<br/>Streamlit]
```

1. **Coleta:** o coletor assina o [Jetstream](https://github.com/bluesky-social/jetstream) e filtra posts marcados como português (`pt`, `pt-BR`). Exclusões feitas na origem também são aplicadas no banco local.
2. **Termos:** cada post vira um conjunto de termos únicos (palavras relevantes e hashtags). URLs, menções, stopwords e risadas (`kkkk`, `rsrs`) são removidas.
3. **Agregação:** para cada janela (15, 30 ou 60 min) o sistema calcula a **taxa** de cada termo, em menções por mil posts. Usar taxa, e não contagem bruta, evita falsos picos quando a coleta pega mais ou menos posts.
4. **Detecção:** um termo está em alta quando a taxa atual fica muitos desvios acima do seu normal:

   $$\text{score} = \frac{\text{taxa}_{t} - \text{mediana}(\text{histórico})}{\max(1{,}4826 \cdot \text{MAD},\ \sigma_{\text{Poisson}})}$$

   Mediana e MAD são robustas a picos antigos. O piso de Poisson impede que um termo inédito com 3 menções vire um "pico infinito". O dashboard também mostra a **velocidade** e a **aceleração** (1ª e 2ª diferenças da taxa).

## Como rodar

Requisitos: Python 3.11+.

```bash
git clone https://github.com/gabbrielnagano/social-trends-br.git
cd social-trends-br
python -m venv .venv && source .venv/bin/activate   # no Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env                                 # opcional: ajuste caminhos e idiomas

# 1) Colete alguns minutos de posts (repita em horários diferentes para formar histórico)
social-trends-collect --minutos 5

# 2) Abra o dashboard
streamlit run app/streamlit_app.py

# Testes e lint
pytest
ruff check .
```

> A detecção precisa de histórico. Com poucas janelas coletadas os resultados são instáveis. O ideal é coletar algumas vezes por dia, por exemplo com um agendador (cron ou GitHub Actions).

## Estrutura

```
src/social_trends/
├── collectors/bluesky.py   # coletor do Jetstream (reconexão + cursor)
├── text.py                 # extração de termos em português
├── storage.py              # DuckDB: gravação, exclusões e agregações
├── detection.py            # z-score robusto, velocidade e aceleração
├── models.py               # Post, Deletion
└── config.py               # variáveis de ambiente
app/streamlit_app.py        # dashboard
tests/                      # pytest
```

## Ética e privacidade

- Usa apenas **posts públicos** e uma **API aberta e oficial** (Jetstream do Bluesky), sem scraping nem automação de navegador.
- A análise é **agregada por termo**: o projeto não cria perfis de pessoas nem infere atributos individuais.
- Posts **apagados na origem são removidos** do banco local durante a coleta.
- O banco fica só na máquina de quem roda o projeto (`data/` está no `.gitignore`).

## Roadmap

- [x] Coletor do Bluesky com filtro de idioma, reconexão e tratamento de exclusões
- [x] Extração de termos em português
- [x] Detecção de tendências com z-score robusto
- [x] Dashboard inicial em Streamlit
- [ ] Coleta agendada (GitHub Actions) + banco hospedado (Supabase/Neon) e deploy público do dashboard
- [ ] Resumo "por que está em alta" e rascunhos de post via LLM (provedor configurável com LiteLLM)
- [ ] Fila de aprovação humana e publicação via APIs oficiais (Bluesky; X opcional)
- [ ] Tópicos emergentes com BERTopic + embeddings em português
- [ ] Análise de sentimento em PT-BR (BERTimbau)
- [ ] Avaliação: comparação com trends oficiais (precisão e antecedência da detecção)
- [ ] Multiusuário com OAuth

## Tecnologias

Python · asyncio/websockets · DuckDB · pandas/NumPy · Streamlit · pytest · Ruff
