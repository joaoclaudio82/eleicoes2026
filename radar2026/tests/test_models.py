"""Testes dos Models do Radar Eleitoral 2026."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402
import pytest  # noqa: E402

from models.aggregator import AgregadorBayesiano  # noqa: E402
from models.entities import Pesquisa, SerieAgregada, DIA_ELEICAO  # noqa: E402
from models.montecarlo import SimuladorSegundoTurno  # noqa: E402
from models.quality import AvaliadorQualidade  # noqa: E402
from models.sentiment import AnalisadorSentimento, LexicoPT, PontoSentimento  # noqa: E402
from models.states import EstimadorEstadual  # noqa: E402


def pesquisa(dia_mes, lula, flavio, instituto="A", margem=2.0, amostra=2000):
    return Pesquisa(
        instituto=instituto, data=date(2026, dia_mes[0], dia_mes[1]),
        turno=1, amostra=amostra, margem=margem,
        valores={"Lula": lula, "Flavio": flavio},
    )


# ---------- agregador bayesiano ----------

def serie_sintetica():
    """Suporte verdadeiro sobe de 36 para 42; instituto B tem viés de +3 pp."""
    rng = np.random.default_rng(7)
    ps = []
    for k, dia in enumerate(range(5, 180, 12)):
        mes, d = 1 + dia // 30, 1 + dia % 28
        verdade = 36 + 6 * dia / 180
        inst = "B" if k % 2 else "A"
        vies = 3.0 if inst == "B" else 0.0
        ps.append(pesquisa((mes, d), verdade + vies + rng.normal(0, 0.8), 30, inst))
    return ps


def test_agregador_recupera_nivel_e_house_effect():
    ps = serie_sintetica()
    serie = AgregadorBayesiano().agregar(ps, "Lula")
    assert serie.dias, "serie vazia"
    # nível no meio da série próximo da verdade (36 + 6*90/180 = 39), com folga
    assert abs(serie.em(90) - 39.0) < 2.5
    # house effect de B maior que o de A em ~3 pp (com shrinkage, aceita 1.5+)
    assert serie.house_effects["B"] - serie.house_effects["A"] > 1.5


def test_agregador_ic_cobre_media():
    serie = AgregadorBayesiano().agregar(serie_sintetica(), "Lula")
    for lo, m, hi in zip(serie.ic_inferior, serie.media, serie.ic_superior):
        assert lo <= m <= hi


def test_agregador_serie_curta_retorna_vazio():
    serie = AgregadorBayesiano().agregar([pesquisa((1, 10), 36, 23)], "Lula")
    assert serie.dias == []


# ---------- Monte Carlo ----------

def serie_constante(valor, dp=1.0):
    dias = list(range(0, DIA_ELEICAO + 1, 7))
    return SerieAgregada(
        candidato="X", dias=dias, media=[valor] * len(dias),
        ic_inferior=[valor - 1.96 * dp] * len(dias),
        ic_superior=[valor + 1.96 * dp] * len(dias),
    )


def test_montecarlo_probabilidades_consistentes():
    r = SimuladorSegundoTurno(semente=1).simular(
        serie_constante(45), serie_constante(40), n=8000
    )
    assert 0.99 <= r.prob_lula + r.prob_flavio <= 1.0  # empate exato é raro
    assert r.prob_lula > 0.6                            # 5 pp de frente
    assert abs(sum(f for _, f in r.histograma) - 1.0) < 5e-3  # arredondado a 4 casas


def test_montecarlo_simetria():
    sim = SimuladorSegundoTurno(semente=3)
    r = sim.simular(serie_constante(42), serie_constante(42), n=8000)
    assert 0.35 < r.prob_lula < 0.65  # cenário parelho fica perto de 50%


# ---------- qualidade e outliers ----------

def test_score_qualidade_ordena_por_criterios():
    aval = AvaliadorQualidade()
    atlas = aval.score("AtlasIntel")
    parana = aval.score("Parana Pesquisas")
    assert 0 <= parana.score <= atlas.score <= 10  # menor erro 2022 domina


def test_outlier_detectado():
    ps = serie_sintetica()
    fora = pesquisa((6, 20), 60, 25, "C", margem=1.5)  # muito acima do agregado
    series = AgregadorBayesiano().agregar_todos(ps + [fora])
    alertas = AvaliadorQualidade().outliers(ps + [fora], series)
    assert any(a.pesquisa.instituto == "C" and a.candidato == "Lula" for a in alertas)


# ---------- estados ----------

def test_agregado_nacional_em_faixa_plausivel():
    est = EstimadorEstadual()
    nacional = est.agregado_nacional()
    assert 35 <= nacional["lula_validos"] <= 65
    assert nacional["lula_validos"] + nacional["flavio_validos"] == pytest.approx(100)
    assert 0 < nacional["cobertura_pesquisas"] < 100


# ---------- sentimento ----------

def test_lexico_sinais():
    lex = LexicoPT()
    assert lex.escore("Candidato lidera e cresce com apoio recorde") > 0
    assert lex.escore("Crise e escândalo derrubam avaliação") < 0
    assert lex.escore("Agenda de terça-feira em Brasília") == 0


def test_correlacao_direcional():
    ana = AnalisadorSentimento()
    sent = [PontoSentimento(semana=s, escore=e, n_noticias=3)
            for s, e in zip(range(0, 70, 7),
                            [-.4, -.35, -.28, -.2, -.1, .02, .16, .32, .5, .7])]  # tom acelera
    dias = list(range(0, 70))
    subida = SerieAgregada(candidato="Lula", dias=dias,
                           media=[35 + 0.002 * d * d for d in dias],  # subida acelerada (diffs variam)
                           ic_inferior=[0] * 70, ic_superior=[0] * 70)
    r = ana.correlacao_com_pesquisas(sent, subida)
    assert r is not None and r > 0.5
