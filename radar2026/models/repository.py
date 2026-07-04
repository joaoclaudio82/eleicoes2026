"""Repositório de dados: carrega pesquisas, institutos, estados e notícias."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from models.entities import Pesquisa, Instituto

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _parse_data(iso: str) -> date:
    return date.fromisoformat(iso)


class RepositorioPesquisas:
    """Fonte única das pesquisas nacionais (arquivo JSON versionável)."""

    def __init__(self, caminho: Path | None = None):
        self.caminho = caminho or DATA_DIR / "polls.json"

    def listar(self, turno: int | None = None) -> list[Pesquisa]:
        bruto = json.loads(self.caminho.read_text(encoding="utf-8"))
        pesquisas = [
            Pesquisa(
                instituto=p["instituto"],
                data=_parse_data(p["data"]),
                turno=p["turno"],
                amostra=p.get("amostra", 1500),
                margem=p.get("margem", 2.0),
                valores=p["valores"],
                metodologia=p.get("metodologia", "presencial"),
                registro_tse=p.get("registro_tse"),
            )
            for p in bruto
        ]
        if turno is not None:
            pesquisas = [p for p in pesquisas if p.turno == turno]
        return sorted(pesquisas, key=lambda p: p.data)

    def adicionar(self, registro: dict) -> None:
        bruto = json.loads(self.caminho.read_text(encoding="utf-8"))
        chave = (registro["instituto"], registro["data"], registro["turno"])
        if any((b["instituto"], b["data"], b["turno"]) == chave for b in bruto):
            return
        bruto.append(registro)
        self.caminho.write_text(
            json.dumps(bruto, ensure_ascii=False, indent=2), encoding="utf-8"
        )


class RepositorioInstitutos:
    def __init__(self, caminho: Path | None = None):
        self.caminho = caminho or DATA_DIR / "institutes.json"

    def mapa(self) -> dict[str, Instituto]:
        bruto = json.loads(self.caminho.read_text(encoding="utf-8"))
        return {
            i["nome"]: Instituto(
                nome=i["nome"],
                metodologia=i.get("metodologia", "presencial"),
                erro_2022=i.get("erro_2022", 3.0),
                registrado_tse=i.get("registrado_tse", True),
            )
            for i in bruto
        }


def carregar_estados() -> list[dict]:
    return json.loads((DATA_DIR / "states.json").read_text(encoding="utf-8"))


def carregar_noticias() -> list[dict]:
    return json.loads((DATA_DIR / "news_sample.json").read_text(encoding="utf-8"))
