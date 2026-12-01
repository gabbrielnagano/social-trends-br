from social_trends.text import extract_terms


def test_extrai_hashtags_e_palavras():
    terms = extract_terms("Que jogo! #Brasileirão começou hoje com o Palmeiras")
    assert "#brasileirão" in terms
    assert "palmeiras" in terms
    assert "jogo" in terms


def test_remove_stopwords_urls_e_mencoes():
    terms = extract_terms("Olha isso @fulano.bsky.social https://exemplo.com/noticia muito bom")
    assert "isso" not in terms
    assert "muito" not in terms
    assert not any("exemplo" in t for t in terms)
    assert not any("fulano" in t for t in terms)
    assert "olha" in terms


def test_ignora_risadas_e_palavras_curtas():
    terms = extract_terms("kkkkkk hahaha rsrs ok vi")
    assert terms == []


def test_termos_unicos_por_post():
    terms = extract_terms("eleição eleição ELEIÇÃO")
    assert terms == ["eleição"]


def test_preserva_hifen_interno():
    assert "pré-venda" in extract_terms("Começou a pré-venda do ingresso")
