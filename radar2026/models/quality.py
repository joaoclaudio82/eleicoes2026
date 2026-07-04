"""Qualidade de pesquisa e detecção de outliers.

Score do instituto em [0, 10], composto por:
  - registro no TSE (peso 0.30): condição de credibilidade formal;
  - metodologia (peso 0.30): presencial > telefônica > painel online;
  - histórico 2022 (peso 0.40): decai com o erro médio absoluto na urna.

Outlier: resíduo da pesquisa frente à média agregada, padronizado pelo
desvio combinado (observação + posterior). |z| > 2.5 sinaliza a pesquisa.
"""
from __future__ import annotations

from dataclasses import dataclass

from models.entities import Pesquisa, SerieAgregada, CANDIDATOS, ROTULOS
from models.repository import RepositorioInstitutos

PESO_METODOLOGIA = {"presencial": 1.0, "telefonica": 0.8, "painel_online": 0.65}


@dataclass
class Avaliacao:
    instituto: str
    score: float
    registrado_tse: bool
    metodologia: str
    erro_2022: float


@dataclass
class Alerta:
    pesquisa: Pesquisa
    candidato: str
    z: float

    @property
    def descricao(self) -> str:
        return (f"{self.pesquisa.instituto} ({self.pesquisa.data:%d/%m}) destoa do "
                f"agregado para {ROTULOS[self.candidato]}: z = {self.z:+.2f}")


class AvaliadorQualidade:
    def __init__(self, repo_institutos: RepositorioInstitutos | None = None):
        self._institutos = (repo_institutos or RepositorioInstitutos()).mapa()

    def score(self, nome: str) -> Avaliacao:
        inst = self._institutos.get(nome)
        if inst is None:
            return Avaliacao(nome, 5.0, True, "presencial", 3.0)
        s_tse = 1.0 if inst.registrado_tse else 0.0
        s_met = PESO_METODOLOGIA.get(inst.metodologia, 0.7)
        s_hist = 1.0 / (1.0 + max(inst.erro_2022, 0.0) / 3.0)
        score = 10.0 * (0.30 * s_tse + 0.30 * s_met + 0.40 * s_hist)
        return Avaliacao(nome, round(score, 1), inst.registrado_tse,
                         inst.metodologia, inst.erro_2022)

    def ranking(self, pesquisas: list[Pesquisa]) -> list[Avaliacao]:
        nomes = sorted({p.instituto for p in pesquisas})
        return sorted((self.score(n) for n in nomes),
                      key=lambda a: a.score, reverse=True)

    def outliers(
        self,
        pesquisas: list[Pesquisa],
        series: dict[str, SerieAgregada],
        limite: float = 2.5,
    ) -> list[Alerta]:
        alertas: list[Alerta] = []
        for p in pesquisas:
            for c in CANDIDATOS:
                serie = series.get(c)
                if not serie or not serie.dias or c not in p.valores:
                    continue
                esperado = serie.em(p.dia) + serie.house_effects.get(p.instituto, 0.0)
                idx = min(range(len(serie.dias)),
                          key=lambda i: abs(serie.dias[i] - p.dia))
                dp_post = (serie.ic_superior[idx] - serie.ic_inferior[idx]) / (2 * 1.96)
                dp_total = (p.desvio() ** 2 + dp_post ** 2) ** 0.5
                z = (p.valores[c] - esperado) / dp_total
                if abs(z) > limite:
                    alertas.append(Alerta(pesquisa=p, candidato=c, z=round(z, 2)))
        return alertas
