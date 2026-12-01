"""Extração de termos (palavras e hashtags) de posts em português."""

from __future__ import annotations

import re
import unicodedata

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
MENTION_RE = re.compile(r"(?<!\w)@[\w.\-]+")
HASHTAG_RE = re.compile(r"(?<!\w)#(\w+)")
# Sequências de letras (com acentos), aceitando hífen interno: "pré-venda", "guarda-chuva".
WORD_RE = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
# Risadas e onomatopeias que viram ruído na contagem.
LAUGH_RE = re.compile(r"k{2,}|(?:ha){2,}h?|(?:he){2,}h?|(?:hu){2,}|(?:rs){2,}|(?:ks){2,}k*")

MIN_WORD_LEN = 3

# Lista enxuta de palavras vazias (PT + EN básico + gírias de internet).
STOPWORDS = frozenset(
    """
    abaixo acima agora ainda alguém algum alguma alguns algumas além ali aqui aquela aquelas
    aquele aqueles aquilo assim até através bem cada coisa coisas com como contra contudo
    cuja cujo das dela delas dele deles demais depois desde dessa dessas desse desses desta
    destas deste destes disso disto dos durante ela elas ele eles enquanto então entre era
    eram essa essas esse esses esta está estamos estão estar estas estava estavam este estes
    estou eu fazer faz fez foi fomos for foram fosse gente hoje isso isto já lhe lhes lá mais
    mas mesma mesmo meu meus minha minhas muita muito muitos nada nem nenhum nessa nesse
    nesta neste ninguém não nós nos nossa nosso num numa nunca né onde ontem outra outro
    outros para pela pelas pelo pelos pois por porque porquê pouco pra pro pros quais qual
    qualquer quando quanto que quem sem ser será serão seria seu seus sim sobre sua suas
    tal também tbm tem têm tendo ter teu teus tipo toda todas todo todos tou tudo uma umas
    uns vai vamos você vocês vou vcs aí daí sei acho sendo sido sou somos estão tava tô
    the and for you your this that with are was were have has had not but just all can get
    out about what when who how its it's they them their from will would there here more
    """.split()
)


def normalize(text: str) -> str:
    """Normaliza Unicode (NFC) e coloca tudo em minúsculas, preservando acentos."""
    return unicodedata.normalize("NFC", text).casefold()


def extract_terms(text: str) -> list[str]:
    """Devolve os termos únicos de um post: hashtags (com '#') e palavras relevantes.

    Cada termo aparece uma vez por post, então a contagem posterior mede
    "quantos posts mencionam o termo", e não quantas vezes ele foi repetido.
    """
    text = normalize(text)
    text = URL_RE.sub(" ", text)
    text = MENTION_RE.sub(" ", text)

    terms: set[str] = set()
    for tag in HASHTAG_RE.findall(text):
        if len(tag) >= 2 and not tag.isdigit():
            terms.add(f"#{tag}")
    text = HASHTAG_RE.sub(" ", text)

    for word in WORD_RE.findall(text):
        if len(word) < MIN_WORD_LEN or word in STOPWORDS or LAUGH_RE.fullmatch(word):
            continue
        terms.add(word)

    return sorted(terms)
