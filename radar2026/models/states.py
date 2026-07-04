"""Cenário estadual: rodadas estaduais (Quaest, abr/2026) x colégio eleitoral.

Converte a vantagem estadual em votos válidos e agrega pelo peso do
eleitorado, estimando a contribuição regional para o placar nacional.
Estados sem pesquisa recebem projeção pelo resultado de 2022 amortecido
em direção ao empate (fator configurável).
"""
from __future__ import annotations

from dataclasses import dataclass

from models.repository import carregar_estados


@dataclass
class EstadoVM:
    uf: str
    nome: str
    eleitorado: float          # milhões
    lula_validos: float        # % votos válidos
    flavio_validos: float
    fonte: str                 # "pesquisa" | "projecao_2022"

    @property
    def vantagem(self) -> float:
        return self.lula_validos - self.flavio_validos


class EstimadorEstadual:
    def __init__(self, amortecimento: float = 0.35):
        # quanto do desvio de 2022 em relação ao empate é preservado
        self.amortecimento = amortecimento

    def cenarios(self) -> list[EstadoVM]:
        saida = []
        for e in carregar_estados():
            if "lula_validos" in e:
                l = float(e["lula_validos"])
                fonte = "pesquisa"
            else:
                base = float(e["lula_2022_validos"])
                l = 50.0 + (base - 50.0) * (1.0 - self.amortecimento)
                fonte = "projecao_2022"
            saida.append(EstadoVM(
                uf=e["uf"], nome=e["nome"], eleitorado=float(e["eleitorado_mi"]),
                lula_validos=round(l, 1), flavio_validos=round(100.0 - l, 1),
                fonte=fonte,
            ))
        return sorted(saida, key=lambda s: s.eleitorado, reverse=True)

    def agregado_nacional(self, estados: list[EstadoVM] | None = None) -> dict:
        estados = estados or self.cenarios()
        total = sum(s.eleitorado for s in estados)
        lula = sum(s.lula_validos * s.eleitorado for s in estados) / total
        cobertura = sum(s.eleitorado for s in estados if s.fonte == "pesquisa") / total
        return {
            "lula_validos": round(lula, 1),
            "flavio_validos": round(100.0 - lula, 1),
            "cobertura_pesquisas": round(100.0 * cobertura, 1),
            "eleitorado_total_mi": round(total, 1),
        }
