"""Simulador Monte Carlo do 2º turno.

Cada iteração:
  1. sorteia o suporte de Lula e Flávio no 1º turno a partir da posterior
     do agregador projetada para 04/out (normal com desvio do IC);
  2. o eleitorado restante (demais candidatos + indecisos) migra segundo
     uma matriz de transferência sorteada de uma Dirichlet, refletindo a
     incerteza sobre o comportamento dos órfãos de 1º turno — abordagem
     análoga à calibração de populações sintéticas do PRISMA;
  3. adiciona um choque comum de campanha (erro sistêmico de pesquisa);
  4. registra o vencedor em votos válidos.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from models.entities import SerieAgregada, DIA_ELEICAO


@dataclass
class ResultadoSimulacao:
    prob_lula: float
    prob_flavio: float
    media_lula: float
    media_flavio: float
    p05_lula: float
    p95_lula: float
    histograma: list          # [(centro_da_diferenca, frequencia)]
    n_simulacoes: int


class SimuladorSegundoTurno:
    # Migração esperada do voto órfão: [para Lula, para Flávio, nulo/abstenção]
    MIGRACAO_BASE = np.array([0.30, 0.35, 0.35])
    CONCENTRACAO = 60.0        # confiança na migração base (Dirichlet)
    CHOQUE_SISTEMICO = 2.0     # dp do erro comum de pesquisas (pp), memória de 2022

    def __init__(self, semente: int | None = 2026):
        self.rng = np.random.default_rng(semente)

    def simular(
        self,
        serie_lula: SerieAgregada,
        serie_flavio: SerieAgregada,
        n: int = 20000,
    ) -> ResultadoSimulacao:
        mu_l, dp_l = self._posterior(serie_lula)
        mu_f, dp_f = self._posterior(serie_flavio)

        base_l = self.rng.normal(mu_l, dp_l, n)
        base_f = self.rng.normal(mu_f, dp_f, n)
        choque = self.rng.normal(0.0, self.CHOQUE_SISTEMICO, n)
        base_l, base_f = base_l + choque, base_f - choque  # erro correlacionado

        orfao = np.clip(100.0 - base_l - base_f, 0.0, 60.0)
        mig = self.rng.dirichlet(self.MIGRACAO_BASE * self.CONCENTRACAO, n)

        total_l = base_l + orfao * mig[:, 0]
        total_f = base_f + orfao * mig[:, 1]
        validos = total_l + total_f
        pct_l = 100.0 * total_l / validos
        pct_f = 100.0 - pct_l

        diff = pct_l - pct_f
        centros, freq = self._histograma(diff)
        return ResultadoSimulacao(
            prob_lula=round(float((diff > 0).mean()), 4),
            prob_flavio=round(float((diff < 0).mean()), 4),
            media_lula=round(float(pct_l.mean()), 2),
            media_flavio=round(float(pct_f.mean()), 2),
            p05_lula=round(float(np.percentile(pct_l, 5)), 2),
            p95_lula=round(float(np.percentile(pct_l, 95)), 2),
            histograma=list(zip(centros, freq)),
            n_simulacoes=n,
        )

    def _posterior(self, serie: SerieAgregada) -> tuple[float, float]:
        if not serie.dias:
            return 40.0, 4.0
        idx = min(range(len(serie.dias)),
                  key=lambda i: abs(serie.dias[i] - DIA_ELEICAO))
        mu = serie.media[idx]
        dp = max((serie.ic_superior[idx] - serie.ic_inferior[idx]) / (2 * 1.96), 0.8)
        return mu, dp

    @staticmethod
    def _histograma(diff: np.ndarray, largura: float = 2.0):
        lim = np.floor(diff.min() / largura) * largura, np.ceil(diff.max() / largura) * largura
        bordas = np.arange(lim[0], lim[1] + largura, largura)
        freq, _ = np.histogram(diff, bins=bordas)
        centros = ((bordas[:-1] + bordas[1:]) / 2).round(1).tolist()
        return centros, (freq / freq.sum()).round(4).tolist()
