"""Atualiza data/polls.json buscando pesquisas na web via API da Anthropic.

Uso:
    export ANTHROPIC_API_KEY=sk-ant-...
    python scripts/atualizar_pesquisas.py

Pede ao modelo (com a ferramenta de web search) as pesquisas nacionais
Lula x Flávio desde 01/01/2026 em JSON compacto e mescla na base local,
com deduplicação por (instituto, data, turno).
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from models.repository import RepositorioPesquisas  # noqa: E402

PROMPT = (
    "Pesquise na web as pesquisas eleitorais NACIONAIS para presidente do Brasil "
    "divulgadas de 01/01/2026 até hoje (Quaest, Datafolha, AtlasIntel, PoderData, "
    "Real Time Big Data, Gerp, Indexa, Paraná Pesquisas). Considere apenas o cenário "
    "Lula (PT) x Flávio Bolsonaro (PL), 1º turno estimulado e simulação de 2º turno. "
    'Responda SOMENTE com JSON válido em uma linha: {"polls":[{"i":"instituto",'
    '"d":"AAAA-MM-DD","t":1,"n":2000,"m":2,"L":36,"F":23}]}. '
    "Até 20 pesquisas, sem texto extra."
)


def buscar() -> list[dict]:
    chave = os.environ.get("ANTHROPIC_API_KEY")
    if not chave:
        raise SystemExit("Defina ANTHROPIC_API_KEY no ambiente.")
    corpo = json.dumps({
        "model": "claude-sonnet-4-6",
        "max_tokens": 1500,
        "messages": [{"role": "user", "content": PROMPT}],
        "tools": [{"type": "web_search_20250305", "name": "web_search"}],
    }).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=corpo,
        headers={
            "Content-Type": "application/json",
            "x-api-key": chave,
            "anthropic-version": "2023-06-01",
        },
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        resp = json.load(r)
    texto = "\n".join(b.get("text", "") for b in resp.get("content", [])
                      if b.get("type") == "text")
    texto = texto.replace("```json", "").replace("```", "").strip()
    ini, fim = texto.find("{"), texto.rfind("}")
    return json.loads(texto[ini:fim + 1]).get("polls", [])


def main() -> None:
    repo = RepositorioPesquisas()
    novas = 0
    for p in buscar():
        if not all(k in p for k in ("i", "d", "t", "L", "F")):
            continue
        repo.adicionar({
            "instituto": p["i"],
            "data": p["d"],
            "turno": int(p["t"]),
            "amostra": int(p.get("n", 1500)),
            "margem": float(p.get("m", 2.0)),
            "valores": {"Lula": float(p["L"]), "Flavio": float(p["F"])},
        })
        novas += 1
    print(f"Base atualizada: {novas} pesquisas processadas (duplicatas ignoradas).")


if __name__ == "__main__":
    main()
