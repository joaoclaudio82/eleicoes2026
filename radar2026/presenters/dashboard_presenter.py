"""Presenter do painel: orquestra os Models e entrega ViewModels prontos.

No padrão MVP, o Presenter concentra a lógica de apresentação: consulta o
repositório, aciona agregador, simulador, avaliador, estimador estadual e
analisador de sentimento, e converte tudo em dicionários simples que a
View (templates Jinja) apenas renderiza — a View não conhece os Models.
"""
from __future__ import annotations

from models.aggregator import AgregadorBayesiano
from models.entities import CANDIDATOS, ROTULOS, DIA_ELEICAO
from models.montecarlo import SimuladorSegundoTurno
from models.quality import AvaliadorQualidade
from models.repository import RepositorioPesquisas
from models.sentiment import AnalisadorSentimento
from models.states import EstimadorEstadual
from views.svg import grafico_series, grafico_histograma, grafico_sentimento

CORES = {"Lula": "#C81E3C", "Flavio": "#1F5FBF"}
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out"]


class DashboardPresenter:
    def __init__(
        self,
        repo: RepositorioPesquisas | None = None,
        agregador: AgregadorBayesiano | None = None,
        simulador: SimuladorSegundoTurno | None = None,
        avaliador: AvaliadorQualidade | None = None,
        estimador: EstimadorEstadual | None = None,
        sentimento: AnalisadorSentimento | None = None,
    ):
        self.repo = repo or RepositorioPesquisas()
        self.agregador = agregador or AgregadorBayesiano()
        self.simulador = simulador or SimuladorSegundoTurno()
        self.avaliador = avaliador or AvaliadorQualidade()
        self.estimador = estimador or EstimadorEstadual()
        self.sentimento = sentimento or AnalisadorSentimento()

    # ---------- caso de uso principal ----------

    def montar_painel(self, turno: int = 1) -> dict:
        pesquisas = self.repo.listar(turno=turno)
        series = self.agregador.agregar_todos(pesquisas)

        vm = {
            "turno": turno,
            "rotulos": ROTULOS,
            "cores": CORES,
            "placar": self._placar(series),
            "grafico": grafico_series(series, pesquisas, CORES, DIA_ELEICAO),
            "house_effects": self._house(series),
            "pesquisas": self._tabela(pesquisas),
            "ranking": self._ranking(pesquisas),
            "alertas": [a.descricao for a in self.avaliador.outliers(pesquisas, series)],
            "estados": self._estados(),
            "sentimento": self._sentimento(series),
        }
        vm["montecarlo"] = self._montecarlo()
        return vm

    # ---------- blocos ----------

    def _placar(self, series) -> list[dict]:
        saida = []
        for c in CANDIDATOS:
            s = series[c]
            if not s.dias:
                saida.append({"cand": c, "rotulo": ROTULOS[c], "media": None})
                continue
            hoje_idx = max(0, len(s.dias) - (DIA_ELEICAO - 183) - 1)  # ~inicio jul
            saida.append({
                "cand": c,
                "rotulo": ROTULOS[c],
                "media": s.media[hoje_idx],
                "ic": (s.ic_inferior[hoje_idx], s.ic_superior[hoje_idx]),
                "proj": s.media[-1],
                "proj_ic": (s.ic_inferior[-1], s.ic_superior[-1]),
                "cor": CORES[c],
            })
        return saida

    def _house(self, series) -> list[dict]:
        nomes = sorted({n for s in series.values() for n in s.house_effects})
        return [
            {
                "instituto": n,
                "Lula": series["Lula"].house_effects.get(n),
                "Flavio": series["Flavio"].house_effects.get(n),
            }
            for n in nomes
        ]

    def _tabela(self, pesquisas) -> list[dict]:
        return [
            {
                "data": f"{p.data.day:02d}/{MESES[p.data.month - 1]}",
                "instituto": p.instituto,
                "lula": p.valores.get("Lula"),
                "flavio": p.valores.get("Flavio"),
                "amostra": p.amostra,
                "margem": p.margem,
                "metodologia": p.metodologia.replace("_", " "),
            }
            for p in reversed(pesquisas)
        ]

    def _ranking(self, pesquisas) -> list[dict]:
        return [
            {"instituto": a.instituto, "score": a.score, "tse": a.registrado_tse,
             "metodologia": a.metodologia.replace("_", " "), "erro_2022": a.erro_2022}
            for a in self.avaliador.ranking(pesquisas)
        ]

    def _montecarlo(self) -> dict:
        p2 = self.repo.listar(turno=2)
        series2 = self.agregador.agregar_todos(p2)
        r = self.simulador.simular(series2["Lula"], series2["Flavio"])
        return {
            "prob_lula": round(100 * r.prob_lula, 1),
            "prob_flavio": round(100 * r.prob_flavio, 1),
            "media_lula": r.media_lula,
            "media_flavio": r.media_flavio,
            "faixa_lula": (r.p05_lula, r.p95_lula),
            "n": r.n_simulacoes,
            "grafico": grafico_histograma(r.histograma, CORES),
        }

    def _estados(self) -> dict:
        estados = self.estimador.cenarios()
        return {
            "tiles": [
                {"uf": e.uf, "nome": e.nome, "lula": e.lula_validos,
                 "flavio": e.flavio_validos, "vantagem": round(e.vantagem, 1),
                 "eleitorado": e.eleitorado, "fonte": e.fonte}
                for e in estados
            ],
            "nacional": self.estimador.agregado_nacional(estados),
        }

    def _sentimento(self, series) -> dict:
        blocos, svgs = [], {}
        for c in CANDIDATOS:
            serie = self.sentimento.serie(c)
            r = self.sentimento.correlacao_com_pesquisas(serie, series[c])
            blocos.append({"cand": c, "rotulo": ROTULOS[c], "correlacao": r,
                           "n_semanas": len(serie)})
            svgs[c] = serie
        return {"blocos": blocos,
                "grafico": grafico_sentimento(svgs, CORES)}
