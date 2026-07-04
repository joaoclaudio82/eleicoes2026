"""Agregador bayesiano com house effects.

Modelo (por candidato):
    mu_t   ~ passeio aleatório gaussiano (variancia diaria tau2)   [suporte latente]
    y_i    = mu_{t(i)} + h_{j(i)} + eps_i,   eps_i ~ N(0, sigma_i^2)
    h_j    ~ N(0, kappa2)                                          [vies do instituto]

Estimação por esperança condicional iterada (estilo EM):
    1. fixa h -> suaviza mu_t com filtro/suavizador de Kalman;
    2. fixa mu -> atualiza h_j por média ponderada dos resíduos,
       encolhida para zero pelo prior (shrinkage bayesiano);
    3. repete até convergir.

O suavizador fornece média e variância a posteriori de mu_t, de onde
saem os intervalos de credibilidade de 95%.
"""
from __future__ import annotations

import numpy as np

from models.entities import Pesquisa, SerieAgregada, CANDIDATOS, DIA_ELEICAO


class AgregadorBayesiano:
    def __init__(self, tau: float = 0.12, kappa: float = 1.5, iteracoes: int = 12):
        self.tau2 = tau ** 2      # variação diária do suporte latente (pp²)
        self.kappa2 = kappa ** 2  # prior dos house effects (pp²)
        self.iteracoes = iteracoes

    # ---------- API pública ----------

    def agregar(self, pesquisas: list[Pesquisa], candidato: str) -> SerieAgregada:
        obs = [(p.dia, p.valores[candidato], p.desvio() ** 2, p.instituto)
               for p in pesquisas if candidato in p.valores]
        if len(obs) < 2:
            return SerieAgregada(candidato=candidato)

        dias_obs = np.array([o[0] for o in obs])
        y = np.array([o[1] for o in obs], dtype=float)
        var = np.array([o[2] for o in obs], dtype=float)
        institutos = [o[3] for o in obs]
        nomes = sorted(set(institutos))
        idx_inst = np.array([nomes.index(i) for i in institutos])

        grade = np.arange(int(dias_obs.min()), DIA_ELEICAO + 1)
        pos_obs = np.searchsorted(grade, dias_obs)

        h = np.zeros(len(nomes))
        mu = suav_var = None
        for _ in range(self.iteracoes):
            mu, suav_var = self._kalman(grade, pos_obs, y - h[idx_inst], var)
            h_novo = self._atualizar_house(y - mu[pos_obs], var, idx_inst, len(nomes))
            if np.max(np.abs(h_novo - h)) < 1e-4:
                h = h_novo
                break
            h = h_novo

        dp = np.sqrt(suav_var)
        return SerieAgregada(
            candidato=candidato,
            dias=grade.tolist(),
            media=np.round(mu, 2).tolist(),
            ic_inferior=np.round(mu - 1.96 * dp, 2).tolist(),
            ic_superior=np.round(mu + 1.96 * dp, 2).tolist(),
            house_effects={n: round(float(v), 2) for n, v in zip(nomes, h)},
        )

    def agregar_todos(self, pesquisas: list[Pesquisa]) -> dict[str, SerieAgregada]:
        return {c: self.agregar(pesquisas, c) for c in CANDIDATOS}

    # ---------- internos ----------

    def _kalman(self, grade, pos_obs, y_corr, var):
        """Filtro + suavizador RTS num passeio aleatório com observações esparsas."""
        n = len(grade)
        m_f = np.zeros(n)   # média filtrada
        p_f = np.zeros(n)   # variância filtrada
        m_p = np.zeros(n)   # média prevista
        p_p = np.zeros(n)   # variância prevista

        obs_por_dia: dict[int, list[int]] = {}
        for k, pos in enumerate(pos_obs):
            obs_por_dia.setdefault(int(pos), []).append(k)

        # prior difuso ancorado na primeira observação
        m, p = float(np.mean(y_corr[:3])), 25.0
        for t in range(n):
            if t > 0:
                p = p + self.tau2
            m_p[t], p_p[t] = m, p
            for k in obs_por_dia.get(t, []):
                g = p / (p + var[k])
                m = m + g * (y_corr[k] - m)
                p = (1 - g) * p
            m_f[t], p_f[t] = m, p

        # suavizador Rauch–Tung–Striebel
        m_s = m_f.copy()
        p_s = p_f.copy()
        for t in range(n - 2, -1, -1):
            c = p_f[t] / p_p[t + 1]
            m_s[t] = m_f[t] + c * (m_s[t + 1] - m_p[t + 1])
            p_s[t] = p_f[t] + c * c * (p_s[t + 1] - p_p[t + 1])
        return m_s, np.maximum(p_s, 1e-6)

    def _atualizar_house(self, residuos, var, idx_inst, n_inst):
        """Posterior normal do vies de cada instituto, com shrinkage kappa2."""
        h = np.zeros(n_inst)
        for j in range(n_inst):
            sel = idx_inst == j
            if not sel.any():
                continue
            w = 1.0 / var[sel]
            precisao = w.sum() + 1.0 / self.kappa2
            h[j] = (w * residuos[sel]).sum() / precisao
        return h - h.mean()  # identificabilidade: vieses somam zero
