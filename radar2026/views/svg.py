"""Gráficos SVG gerados no servidor — a View não depende de JavaScript.

Funções puras: recebem estruturas simples e devolvem strings SVG.
"""
from __future__ import annotations

L, T, W, H = 46, 16, 860, 300          # margens e dimensões do plano
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out"]
INICIO_MES = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273]


def _x(dia: int, dmax: int) -> float:
    return L + (dia / dmax) * (W - L - 14)


def _y(v: float, ymin: float, ymax: float) -> float:
    return T + (ymax - v) / (ymax - ymin) * (H - T - 34)


def grafico_series(series: dict, pesquisas: list, cores: dict, dia_eleicao: int) -> str:
    ymin, ymax = 15, 55
    dmax = dia_eleicao + 8
    partes = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Serie agregada de pesquisas">']

    for v in range(20, 56, 10):
        y = _y(v, ymin, ymax)
        partes.append(f'<line x1="{L}" y1="{y:.0f}" x2="{W-14}" y2="{y:.0f}" stroke="#E7EAEF"/>')
        partes.append(f'<text x="{L-8}" y="{y+4:.0f}" text-anchor="end" font-size="11" fill="#5B6577">{v}%</text>')
    for m, d in zip(MESES, INICIO_MES):
        x = _x(d, dmax)
        partes.append(f'<text x="{x:.0f}" y="{H-12}" font-size="11" fill="#5B6577">{m}</text>')

    xe = _x(dia_eleicao, dmax)
    partes.append(f'<line x1="{xe:.0f}" y1="{T}" x2="{xe:.0f}" y2="{H-30}" stroke="#101C33" stroke-dasharray="4 4"/>')
    partes.append(f'<text x="{xe-4:.0f}" y="{T+10}" text-anchor="end" font-size="11" fill="#101C33">04/out</text>')

    for cand, serie in series.items():
        if not serie.dias:
            continue
        cor = cores[cand]
        banda = " ".join(
            f"{_x(d, dmax):.1f},{_y(v, ymin, ymax):.1f}"
            for d, v in zip(serie.dias, serie.ic_superior)
        ) + " " + " ".join(
            f"{_x(d, dmax):.1f},{_y(v, ymin, ymax):.1f}"
            for d, v in zip(reversed(serie.dias), reversed(serie.ic_inferior))
        )
        partes.append(f'<polygon points="{banda}" fill="{cor}" opacity="0.12"/>')
        linha = " ".join(
            f"{_x(d, dmax):.1f},{_y(v, ymin, ymax):.1f}"
            for d, v in zip(serie.dias, serie.media)
        )
        partes.append(f'<polyline points="{linha}" fill="none" stroke="{cor}" stroke-width="2.5"/>')

    for p in pesquisas:
        for cand, cor in cores.items():
            if cand in p.valores:
                cx, cy = _x(p.dia, dmax), _y(p.valores[cand], ymin, ymax)
                partes.append(
                    f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.5" fill="{cor}">'
                    f"<title>{p.instituto} {p.data:%d/%m}: {p.valores[cand]}%</title></circle>"
                )
    partes.append("</svg>")
    return "".join(partes)


def grafico_histograma(histograma: list, cores: dict) -> str:
    if not histograma:
        return ""
    w, h, ml = 860, 190, 40
    fmax = max(f for _, f in histograma) or 1
    n = len(histograma)
    bw = (w - ml - 14) / n
    partes = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Distribuicao da diferenca Lula menos Flavio">']
    for i, (centro, freq) in enumerate(histograma):
        bh = (freq / fmax) * (h - 52)
        x = ml + i * bw
        cor = cores["Lula"] if centro > 0 else cores["Flavio"]
        partes.append(f'<rect x="{x:.1f}" y="{h-32-bh:.1f}" width="{bw-2:.1f}" height="{bh:.1f}" fill="{cor}" opacity="0.85">'
                      f"<title>{centro:+.0f} pp: {100*freq:.1f}%</title></rect>")
        if i % max(1, n // 10) == 0:
            partes.append(f'<text x="{x+bw/2:.0f}" y="{h-14}" text-anchor="middle" font-size="10" fill="#5B6577">{centro:+.0f}</text>')
    x0 = ml + (0 - histograma[0][0]) / (histograma[-1][0] - histograma[0][0]) * (n - 1) * bw + bw / 2
    partes.append(f'<line x1="{x0:.0f}" y1="10" x2="{x0:.0f}" y2="{h-30}" stroke="#101C33" stroke-dasharray="3 3"/>')
    partes.append(f'<text x="{w/2:.0f}" y="{h-2}" text-anchor="middle" font-size="10" fill="#5B6577">diferenca em pontos de votos validos (Lula - Flavio)</text>')
    partes.append("</svg>")
    return "".join(partes)


def grafico_sentimento(series_por_cand: dict, cores: dict) -> str:
    w, h, ml = 860, 170, 40
    partes = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Serie de sentimento por semana">']
    y0 = h / 2 - 8
    partes.append(f'<line x1="{ml}" y1="{y0:.0f}" x2="{w-14}" y2="{y0:.0f}" stroke="#C6CBD4"/>')
    partes.append(f'<text x="{ml-6}" y="{y0+4:.0f}" text-anchor="end" font-size="10" fill="#5B6577">0</text>')
    dmax = 200
    for cand, serie in series_por_cand.items():
        if not serie:
            continue
        cor = cores[cand]
        pts = " ".join(
            f"{ml + (p.semana / dmax) * (w - ml - 14):.1f},{y0 - p.escore * (h/2 - 24):.1f}"
            for p in serie
        )
        partes.append(f'<polyline points="{pts}" fill="none" stroke="{cor}" stroke-width="2"/>')
        for p in serie:
            x = ml + (p.semana / dmax) * (w - ml - 14)
            y = y0 - p.escore * (h / 2 - 24)
            partes.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{cor}">'
                          f"<title>semana {p.semana}: {p.escore:+.2f} ({p.n_noticias} noticias)</title></circle>")
    partes.append(f'<text x="{w/2:.0f}" y="{h-4}" text-anchor="middle" font-size="10" fill="#5B6577">tom medio semanal das manchetes (-1 a +1)</text>')
    partes.append("</svg>")
    return "".join(partes)
