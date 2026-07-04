# Radar Eleitoral 2026 — Python + MVP

Agregador de pesquisas presidenciais (cenário Lula × Flávio Bolsonaro) com cinco módulos analíticos, organizado no padrão **Model–View–Presenter**.

## Arquitetura

```
radar2026/
├── app.py                      # composição: rotas finas → Presenter
├── models/                     # MODEL: domínio e serviços analíticos
│   ├── entities.py             # Pesquisa, Instituto, SerieAgregada
│   ├── repository.py           # persistência JSON (pesquisas, institutos, estados, notícias)
│   ├── aggregator.py           # 1) agregador bayesiano com house effects
│   ├── montecarlo.py           # 2) simulador Monte Carlo do 2º turno
│   ├── quality.py              # 3) score de qualidade + detector de outliers
│   ├── states.py               # 4) cenário estadual × colégio eleitoral
│   └── sentiment.py            # 5) sentimento em manchetes × pesquisas
├── presenters/
│   └── dashboard_presenter.py  # PRESENTER: orquestra Models, monta ViewModels
├── views/
│   ├── svg.py                  # VIEW: gráficos SVG gerados no servidor (sem JS)
│   └── templates/dashboard.html
├── scripts/atualizar_pesquisas.py  # busca pesquisas na web via API Anthropic
├── data/                       # polls.json, institutes.json, states.json, news_sample.json
└── tests/test_models.py        # pytest (10 testes)
```

A View não conhece os Models: recebe apenas dicionários prontos do Presenter. Todos os serviços do Presenter entram por injeção de dependência, o que facilita testes e substituição (por exemplo, trocar o classificador léxico pelo seu BERT português ajustado).

## Execução

```bash
pip install -r requirements.txt
python -m pytest tests/ -q        # 10 testes
python app.py                     # http://localhost:5000  (?turno=1 ou ?turno=2)
```

Atualização da base pela web (requer chave da Anthropic):

```bash
export ANTHROPIC_API_KEY=sk-ant-...
python scripts/atualizar_pesquisas.py
```

Há também a rota `GET /api/painel?turno=1|2` com o ViewModel completo em JSON.

## Os cinco módulos

**1. Agregador bayesiano com house effects** (`aggregator.py`). Modelo de espaço de estados: o suporte latente segue um passeio aleatório diário e cada observação soma o viés do instituto e o ruído amostral. A estimação alterna suavizador de Kalman (RTS) para a série latente e posterior normal com *shrinkage* para os vieses (identificados com soma zero), no espírito dos agregadores tipo FiveThirtyEight. Saída: média, intervalo de credibilidade de 95% e viés por instituto, com projeção até 04/out.

**2. Simulador Monte Carlo do 2º turno** (`montecarlo.py`). Sorteia o suporte dos dois candidatos da posterior projetada, aplica um choque sistêmico correlacionado de ±2 pp (o erro coletivo de 2022) e migra o voto órfão por uma matriz de transferência sorteada de uma Dirichlet — a mesma lógica de incerteza estrutural usada na calibração de populações sintéticas do PRISMA. Reporta probabilidade de vitória, faixa de 90% e a distribuição da diferença.

**3. Qualidade e outliers** (`quality.py`). Score do instituto em [0, 10] combinando registro no TSE (0,30), metodologia (0,30) e erro histórico de 2022 (0,40). Outliers por resíduo padronizado contra o agregado, já descontado o house effect: |z| > 2,5 gera alerta no painel.

**4. Cenário estadual × colégio eleitoral** (`states.py`). Converte as rodadas estaduais da Quaest (abr/2026) em votos válidos, pondera pelo eleitorado de cada UF e projeta os estados sem pesquisa a partir de 2022 com amortecimento em direção ao empate. O painel mostra o cartograma de tiles e o agregado nacional com a cobertura amostral.

**5. Sentimento × pesquisas** (`sentiment.py`). Série semanal do tom das manchetes por candidato (léxico PT-BR por padrão; interface plugável para o seu `neuralmind/bert-base-portuguese-cased` ajustado) e correlação de Pearson entre a variação do tom e a variação do suporte agregado. A amostra de notícias incluída é ilustrativa; em produção, conecte um coletor RSS/GDELT.

## Avisos metodológicos

- A base semente contém apenas pesquisas nacionais verificadas (Quaest jan, Indexa mai, Real Time Big Data mai); complete a série com o script de atualização antes de qualquer leitura fina.
- Valores de `erro_2022`, migração de voto órfão e eleitorado por UF são aproximações declaradas nos arquivos de dados; ajuste conforme suas fontes.
- Pesquisa eleitoral é retrato de momento: as projeções extrapolam o estado atual e não constituem previsão do resultado.
