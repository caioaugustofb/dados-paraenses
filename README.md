# Pecuária bovina e desmatamento nos municípios do Pará (2008–2023)

Projeto de Ciência de Dados (CESUPA) — Tema 1: Desmatamento e uso da terra.

Pergunta: entre 2008 e 2023, a expansão da pecuária bovina explica a
distribuição e a dinâmica do desmatamento nos municípios do Pará?

## Entregáveis

| Entregável | Onde |
|---|---|
| Documento de pesquisa (tema, pergunta, hipóteses, datasets) | `docs/pesquisa.md` |
| Pipeline bronze, silver e gold | `src/bronze.py`, `src/silver.py`, `src/gold.py`, `run.py` |
| Camada gold documentada (tabelas, dicionário, mapa de hipóteses) | `notebooks/gold.ipynb` |
| Registro de decisões | `docs/decisoes.md` |

## Como reexecutar do zero

Requisitos: Python 3.11 ou superior (testado no 3.13) e acesso à internet
(as fontes são baixadas na hora). Para conferir a versão: `python3 --version`
(macOS/Linux) ou `python --version` (Windows).

macOS / Linux:

```bash
pip3 install -r requirements.txt
python3 run.py
```

Windows (PowerShell ou Prompt de Comando):

```bash
python -m pip install -r requirements.txt
python run.py
```

O `run.py` executa, em ordem:

1. **Bronze**: baixa a tabela municipal do PRODES (INPE) e a tabela 3939 da PPM
   (IBGE, via API SIDRA) para `data/bronze/<fonte>/<data>/`, com um
   `metadata.json` (URL, data da coleta, SHA-256).
2. **Silver**: limpa, tipa, passa para formato longo, harmoniza a chave
   (código IBGE + ano) e roda validações de qualidade. Grava Parquet e
   `validacoes.json` em `data/silver/`. O pipeline para se alguma validação
   falhar.
3. **Gold**: gera as tabelas analíticas, o dicionário de dados e o mapa
   hipótese → tabela em `data/gold/`.
4. **Notebook**: executa `notebooks/gold.ipynb` com os dados da gold.

Para refazer só silver, gold e notebook a partir da última coleta:

```bash
python3 run.py --sem-coleta    # no Windows: python run.py --sem-coleta
```

Os dados não ficam no git, porque o pipeline os recria. Só os `metadata.json` da
bronze são versionados, para registrar o que foi coletado e quando.

## Estrutura

```
docs/        pesquisa.md, decisoes.md, enunciado.pdf
src/         bronze.py, silver.py, gold.py
notebooks/   gold.ipynb
data/        bronze/, silver/, gold/ (gerados)
referencias/ bibliografia
run.py       orquestra o pipeline
```

## Ferramentas

Python e DuckDB. As transformações são escritas em SQL dentro do DuckDB, o que
deixa cada decisão legível no código. A gold é gravada em Parquet.
