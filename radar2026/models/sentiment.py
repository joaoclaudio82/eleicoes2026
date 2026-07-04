"""Análise de sentimento de manchetes e correlação com as pesquisas.

Camada 1 (padrão): léxico PT-BR compacto, sem dependências pesadas —
suficiente para série temporal semanal de tom por candidato.
Camada 2 (plugável): a interface ClassificadorSentimento aceita qualquer
modelo (ex.: neuralmind/bert-base-portuguese-cased ajustado no seu
dataset de emoções) via injeção no construtor.

A correlação de Pearson é calculada entre a variação semanal do tom e a
variação do suporte agregado do candidato na mesma janela.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

import numpy as np

from models.entities import SerieAgregada, DIA_ZERO
from models.repository import carregar_noticias

POSITIVAS = {
    "aprovacao", "cresce", "avanca", "lidera", "vitoria", "melhora", "recorde",
    "queda do desemprego", "alta do emprego", "sobe", "amplia", "conquista",
    "apoio", "consolida", "recupera", "elogia", "acordo", "investimento",
}
NEGATIVAS = {
    "rejeicao", "cai", "queda", "crise", "escandalo", "denuncia", "inflacao",
    "recua", "derrota", "critica", "investigacao", "desgaste", "impopular",
    "protesto", "corrupcao", "recessao", "perde", "desaprova",
}


def _normalizar(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


class LexicoPT:
    """Classificador léxico simples: escore em [-1, 1]."""

    def escore(self, texto: str) -> float:
        t = _normalizar(texto)
        tokens = set(re.findall(r"[a-z]+", t))
        pos = sum(1 for w in POSITIVAS if " " in w and w in t) + len(tokens & POSITIVAS)
        neg = sum(1 for w in NEGATIVAS if " " in w and w in t) + len(tokens & NEGATIVAS)
        total = pos + neg
        return 0.0 if total == 0 else (pos - neg) / total


@dataclass
class PontoSentimento:
    semana: int          # dia do ano do início da semana
    escore: float
    n_noticias: int


class AnalisadorSentimento:
    def __init__(self, classificador=None):
        self.clf = classificador or LexicoPT()

    def serie(self, candidato: str, noticias: list[dict] | None = None) -> list[PontoSentimento]:
        noticias = noticias if noticias is not None else carregar_noticias()
        semanas: dict[int, list[float]] = {}
        for n in noticias:
            if n["candidato"] != candidato:
                continue
            dia = (date.fromisoformat(n["data"]) - DIA_ZERO).days
            semanas.setdefault((dia // 7) * 7, []).append(self.clf.escore(n["titulo"]))
        return [
            PontoSentimento(semana=s, escore=round(float(np.mean(v)), 3), n_noticias=len(v))
            for s, v in sorted(semanas.items())
        ]

    def correlacao_com_pesquisas(
        self, serie_sent: list[PontoSentimento], serie_agg: SerieAgregada
    ) -> float | None:
        """Pearson entre variação semanal do tom e do suporte agregado."""
        if len(serie_sent) < 3 or not serie_agg.dias:
            return None
        tons = np.array([p.escore for p in serie_sent])
        suporte = np.array([serie_agg.em(p.semana) for p in serie_sent])
        d_tom, d_sup = np.diff(tons), np.diff(suporte)
        if d_tom.std() < 1e-9 or d_sup.std() < 1e-9:
            return None
        r = np.corrcoef(d_tom, d_sup)[0, 1]
        return round(float(r), 3)
