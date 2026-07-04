"""Composição do MVP: rotas finas que delegam ao Presenter.

Executar:  python app.py  →  http://localhost:5000
"""
from __future__ import annotations

from flask import Flask, render_template, request, jsonify

from presenters.dashboard_presenter import DashboardPresenter

app = Flask(__name__, template_folder="views/templates")
presenter = DashboardPresenter()


@app.get("/")
def painel():
    turno = 1 if request.args.get("turno", "1") != "2" else 2
    return render_template("dashboard.html", vm=presenter.montar_painel(turno))


@app.get("/api/painel")
def api_painel():
    """ViewModel em JSON, útil para integrar com outros frontends."""
    turno = 1 if request.args.get("turno", "1") != "2" else 2
    vm = presenter.montar_painel(turno)
    vm.pop("grafico", None)
    vm["montecarlo"].pop("grafico", None)
    vm["sentimento"].pop("grafico", None)
    return jsonify(vm)


if __name__ == "__main__":
    app.run(debug=True)
