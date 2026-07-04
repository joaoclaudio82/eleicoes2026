"""Entidades de domínio do Radar Eleitoral 2026 (camada Model)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


CANDIDATOS = ("Lula", "Flavio")
ROTULOS = {"Lula": "Lula (PT)", "Flavio": "Flávio Bolsonaro (PL)"}
DIA_ZERO = date(2026, 1, 1)
DIA_ELEICAO = (date(2026, 10, 4) - DIA_ZERO).days  # 276


@dataclass(frozen=True)
class Pesquisa:
    """Uma pesquisa de intenção de voto (cenário Lula x Flávio)."""

    instituto: str
    data: date
    turno: int                      # 1 ou 2
    amostra: int
    margem: float                   # pontos percentuais
    valores: dict                   # {"Lula": 36.0, "Flavio": 23.0}
    metodologia: str = "presencial" # presencial | telefonica | painel_online
    registro_tse: str | None = None

    @property
    def dia(self) -> int:
        return (self.data - DIA_ZERO).days

    def desvio(self) -> float:
        """Desvio-padrão aproximado da observação a partir da margem (95%)."""
        return max(self.margem / 1.96, 0.5)


@dataclass(frozen=True)
class Instituto:
    nome: str
    metodologia: str = "presencial"
    erro_2022: float = 3.0          # erro médio absoluto na eleição de 2022 (pp)
    registrado_tse: bool = True


@dataclass
class SerieAgregada:
    """Saída do agregador bayesiano para um candidato."""

    candidato: str
    dias: list = field(default_factory=list)
    media: list = field(default_factory=list)
    ic_inferior: list = field(default_factory=list)
    ic_superior: list = field(default_factory=list)
    house_effects: dict = field(default_factory=dict)  # instituto -> vies (pp)

    def em(self, dia: int) -> float:
        if not self.dias:
            return float("nan")
        idx = min(range(len(self.dias)), key=lambda i: abs(self.dias[i] - dia))
        return self.media[idx]
