"""Camada gold: tabelas analiticas que integram PRODES e PPM.

Unidade espacial: municipio, exceto Santarem + Mojui dos Campos, que formam uma
area minima comparavel (AMC) porque Mojui foi instalado em 2013 (decisao 9).
Recorte: anos PRODES 2008-2023.
"""

from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
SILVER = RAIZ / "data" / "silver"
GOLD = RAIZ / "data" / "gold"

ANO_INICIO, ANO_FIM = 2008, 2023
COD_SANTAREM, COD_MOJUI = "1506807", "1504752"


def criar_tabelas(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(f"""
        CREATE OR REPLACE TABLE ppm AS SELECT * FROM '{SILVER / "ppm_bovino.parquet"}';
        CREATE OR REPLACE TABLE inc AS SELECT * FROM '{SILVER / "prodes_incremento.parquet"}';
        CREATE OR REPLACE TABLE mb  AS SELECT * FROM '{SILVER / "prodes_municipio_bioma.parquet"}';

        -- Mapa municipio -> unidade de analise
        CREATE OR REPLACE TABLE unidade AS
        SELECT DISTINCT
            cod_ibge,
            CASE WHEN cod_ibge = '{COD_MOJUI}' THEN '{COD_SANTAREM}' ELSE cod_ibge END AS cod_unidade
        FROM ppm;

        CREATE OR REPLACE TABLE nome_unidade AS
        SELECT DISTINCT
            u.cod_unidade,
            CASE WHEN u.cod_unidade = '{COD_SANTAREM}' THEN 'Santarém + Mojuí dos Campos'
                 ELSE p.municipio END AS nome_unidade,
            u.cod_unidade = '{COD_SANTAREM}' AS eh_amc
        FROM unidade u JOIN ppm p ON p.cod_ibge = u.cod_unidade;
    """)

    # Area da unidade: soma dos recortes por bioma (decisao 7)
    con.execute("""
        CREATE OR REPLACE TABLE area_unidade AS
        SELECT u.cod_unidade, sum(mb.area_km2) AS area_km2
        FROM mb JOIN unidade u USING (cod_ibge)
        GROUP BY 1;
    """)

    # Desmatamento por unidade x ano, somando os biomas (decisao 7)
    con.execute("""
        CREATE OR REPLACE TABLE desmat_unidade_ano AS
        SELECT
            u.cod_unidade,
            inc.ano_prodes AS ano,
            sum(inc.incremento_km2)                                            AS incremento_km2,
            sum(inc.incremento_km2) FILTER (WHERE inc.bioma = 'Amazônia')     AS incremento_amazonia_km2,
            coalesce(sum(inc.incremento_km2) FILTER (WHERE inc.bioma = 'Cerrado'), 0) AS incremento_cerrado_km2
        FROM inc JOIN unidade u USING (cod_ibge)
        GROUP BY 1, 2;
    """)

    # Rebanho por unidade x ano. Para a AMC, a soma ignora o NULL de Mojui antes
    # de 2013, quando o territorio ainda era contado em Santarem (decisao 9).
    con.execute("""
        CREATE OR REPLACE TABLE rebanho_unidade_ano AS
        SELECT u.cod_unidade, p.ano, sum(p.rebanho_bovino) AS rebanho_bovino
        FROM ppm p JOIN unidade u USING (cod_ibge)
        GROUP BY 1, 2;

        CREATE OR REPLACE TABLE rebanho_unidade_ano AS
        SELECT *,
            rebanho_bovino - lag(rebanho_bovino) OVER w AS delta_rebanho,
            coalesce(
                lag(rebanho_bovino) OVER w >= 1000
                AND (rebanho_bovino >= 2 * lag(rebanho_bovino) OVER w
                     OR rebanho_bovino <= 0.5 * lag(rebanho_bovino) OVER w),
                false) AS flag_atipico
        FROM rebanho_unidade_ano
        WINDOW w AS (PARTITION BY cod_unidade ORDER BY ano);
    """)

    # ---- gold_painel_municipio_ano (H1, H3) ----
    con.execute(f"""
        CREATE OR REPLACE TABLE gold_painel_municipio_ano AS
        SELECT
            d.cod_unidade,
            n.nome_unidade,
            n.eh_amc,
            d.ano,
            d.incremento_km2,
            d.incremento_amazonia_km2,
            d.incremento_cerrado_km2,
            a.area_km2,
            100 * d.incremento_km2 / a.area_km2      AS incremento_por_100km2,
            r0.rebanho_bovino                         AS rebanho_bovino,
            r0.rebanho_bovino - r0.delta_rebanho      AS rebanho_bovino_ano_anterior,
            r0.delta_rebanho                          AS delta_rebanho_t,
            r1.delta_rebanho                          AS delta_rebanho_t1,
            r2.delta_rebanho                          AS delta_rebanho_t2,
            (r0.flag_atipico OR r1.flag_atipico OR r2.flag_atipico) AS flag_rebanho_atipico_janela
        FROM desmat_unidade_ano d
        JOIN nome_unidade n USING (cod_unidade)
        JOIN area_unidade a USING (cod_unidade)
        LEFT JOIN rebanho_unidade_ano r0 ON r0.cod_unidade = d.cod_unidade AND r0.ano = d.ano
        LEFT JOIN rebanho_unidade_ano r1 ON r1.cod_unidade = d.cod_unidade AND r1.ano = d.ano + 1
        LEFT JOIN rebanho_unidade_ano r2 ON r2.cod_unidade = d.cod_unidade AND r2.ano = d.ano + 2
        WHERE d.ano BETWEEN {ANO_INICIO} AND {ANO_FIM}
        ORDER BY d.cod_unidade, d.ano;
    """)

    # ---- gold_resumo_municipio (H1, H2) ----
    con.execute(f"""
        CREATE OR REPLACE TABLE gold_resumo_municipio AS
        WITH base AS (
            SELECT
                p.cod_unidade,
                any_value(p.nome_unidade)  AS nome_unidade,
                any_value(p.eh_amc)        AS eh_amc,
                any_value(p.area_km2)      AS area_km2,
                sum(p.incremento_km2)      AS desmatamento_acumulado_km2,
                count(*) FILTER (WHERE p.flag_rebanho_atipico_janela) AS anos_com_rebanho_atipico
            FROM gold_painel_municipio_ano p
            GROUP BY 1
        ),
        reb AS (
            SELECT cod_unidade,
                any_value(rebanho_bovino) FILTER (WHERE ano = {ANO_INICIO - 1}) AS rebanho_inicio,
                any_value(rebanho_bovino) FILTER (WHERE ano = {ANO_FIM})       AS rebanho_fim
            FROM rebanho_unidade_ano GROUP BY 1
        ),
        juntos AS (
            SELECT b.*,
                r.rebanho_inicio AS rebanho_{ANO_INICIO - 1},
                r.rebanho_fim    AS rebanho_{ANO_FIM},
                r.rebanho_fim - r.rebanho_inicio AS delta_rebanho_periodo,
                CASE WHEN r.rebanho_inicio > 0
                     THEN 100.0 * (r.rebanho_fim - r.rebanho_inicio) / r.rebanho_inicio END AS delta_rebanho_periodo_pct,
                100 * b.desmatamento_acumulado_km2 / b.area_km2 AS desmatamento_acumulado_por_100km2
            FROM base b JOIN reb r USING (cod_unidade)
        )
        SELECT *,
            desmatamento_acumulado_km2 / sum(desmatamento_acumulado_km2) OVER () AS participacao_desmatamento,
            row_number() OVER (ORDER BY desmatamento_acumulado_km2 DESC, cod_unidade) AS ranking_desmatamento,
            sum(desmatamento_acumulado_km2) OVER (ORDER BY desmatamento_acumulado_km2 DESC, cod_unidade
                ROWS UNBOUNDED PRECEDING) / sum(desmatamento_acumulado_km2) OVER () AS participacao_acumulada
        FROM juntos
        ORDER BY ranking_desmatamento;

        ALTER TABLE gold_resumo_municipio ADD COLUMN top10_desmatamento BOOLEAN;
        UPDATE gold_resumo_municipio SET top10_desmatamento = ranking_desmatamento <= 10;
    """)

    # ---- gold_serie_estadual (apoio a H3: visao agregada do estado) ----
    con.execute("""
        CREATE OR REPLACE TABLE gold_serie_estadual AS
        SELECT
            ano,
            sum(incremento_km2)        AS incremento_km2,
            sum(rebanho_bovino)        AS rebanho_bovino,
            sum(delta_rebanho_t)       AS delta_rebanho_t,
            sum(delta_rebanho_t1)      AS delta_rebanho_t1,
            sum(delta_rebanho_t2)      AS delta_rebanho_t2
        FROM gold_painel_municipio_ano
        GROUP BY ano ORDER BY ano;
    """)


DICIONARIO = {
    "gold_painel_municipio_ano": {
        "_grao": "Uma linha por unidade de análise x ano PRODES (2008-2023)",
        "cod_unidade": ("Código IBGE de 7 dígitos da unidade; para a AMC, o código de Santarém", "-", "IBGE"),
        "nome_unidade": ("Nome do município (ou da AMC)", "-", "IBGE (SIDRA)"),
        "eh_amc": ("Verdadeiro para a área mínima comparável Santarém + Mojuí dos Campos", "-", "derivado"),
        "ano": ("Ano PRODES t (desmatamento de agosto/t-1 a julho/t) pareado com o rebanho de 31/12/t", "ano", "PRODES/PPM"),
        "incremento_km2": ("Desmatamento (corte raso) detectado no ano, somando Amazônia e Cerrado", "km²", "PRODES"),
        "incremento_amazonia_km2": ("Parcela do incremento no bioma Amazônia", "km²", "PRODES"),
        "incremento_cerrado_km2": ("Parcela do incremento no bioma Cerrado (0 se o município não tem Cerrado)", "km²", "PRODES"),
        "area_km2": ("Área total da unidade (soma dos recortes por bioma)", "km²", "PRODES"),
        "incremento_por_100km2": ("Incremento normalizado pela área: km² desmatados a cada 100 km² de território", "km²/100 km²", "derivado"),
        "rebanho_bovino": ("Efetivo de bovinos em 31/12 do ano", "cabeças", "PPM"),
        "rebanho_bovino_ano_anterior": ("Efetivo de bovinos em 31/12 do ano anterior", "cabeças", "PPM"),
        "delta_rebanho_t": ("Variação do rebanho no ano t (rebanho t - rebanho t-1)", "cabeças", "derivado"),
        "delta_rebanho_t1": ("Variação do rebanho no ano t+1 (rebanho t+1 - rebanho t)", "cabeças", "derivado"),
        "delta_rebanho_t2": ("Variação do rebanho no ano t+2 (rebanho t+2 - rebanho t+1)", "cabeças", "derivado"),
        "flag_rebanho_atipico_janela": ("Verdadeiro se alguma variação anual em t, t+1 ou t+2 dobrou ou caiu pela metade (base >= 1000 cabeças)", "-", "derivado"),
    },
    "gold_resumo_municipio": {
        "_grao": "Uma linha por unidade de análise (143 unidades), período 2008-2023",
        "cod_unidade": ("Código IBGE de 7 dígitos da unidade", "-", "IBGE"),
        "nome_unidade": ("Nome do município (ou da AMC)", "-", "IBGE (SIDRA)"),
        "eh_amc": ("Verdadeiro para a AMC Santarém + Mojuí dos Campos", "-", "derivado"),
        "area_km2": ("Área total da unidade", "km²", "PRODES"),
        "desmatamento_acumulado_km2": ("Soma dos incrementos PRODES de 2008 a 2023", "km²", "PRODES"),
        "anos_com_rebanho_atipico": ("Quantidade de anos do painel com flag_rebanho_atipico_janela", "anos", "derivado"),
        "rebanho_2007": ("Efetivo bovino em 31/12/2007 (linha de base)", "cabeças", "PPM"),
        "rebanho_2023": ("Efetivo bovino em 31/12/2023", "cabeças", "PPM"),
        "delta_rebanho_periodo": ("rebanho_2023 - rebanho_2007", "cabeças", "derivado"),
        "delta_rebanho_periodo_pct": ("Variação percentual do rebanho no período", "%", "derivado"),
        "desmatamento_acumulado_por_100km2": ("Desmatamento acumulado a cada 100 km² de território", "km²/100 km²", "derivado"),
        "participacao_desmatamento": ("Fração do desmatamento acumulado do estado na unidade", "fração (0-1)", "derivado"),
        "ranking_desmatamento": ("Posição no ranking de desmatamento acumulado (1 = maior)", "posição", "derivado"),
        "participacao_acumulada": ("Fração acumulada do desmatamento do estado até esta posição do ranking", "fração (0-1)", "derivado"),
        "top10_desmatamento": ("Verdadeiro para as 10 unidades com maior desmatamento acumulado", "-", "derivado"),
    },
    "gold_serie_estadual": {
        "_grao": "Uma linha por ano PRODES (2008-2023), total do Pará",
        "ano": ("Ano PRODES t pareado com o rebanho de 31/12/t", "ano", "PRODES/PPM"),
        "incremento_km2": ("Desmatamento total do estado no ano", "km²", "PRODES"),
        "rebanho_bovino": ("Efetivo bovino total do estado em 31/12", "cabeças", "PPM"),
        "delta_rebanho_t": ("Variação do rebanho estadual no ano t", "cabeças", "derivado"),
        "delta_rebanho_t1": ("Variação do rebanho estadual no ano t+1", "cabeças", "derivado"),
        "delta_rebanho_t2": ("Variação do rebanho estadual no ano t+2", "cabeças", "derivado"),
    },
}

MAPA_HIPOTESES = [
    ("H1", "gold_resumo_municipio", "delta_rebanho_periodo, desmatamento_acumulado_km2 (e versões normalizadas)",
     "Correlação de Spearman entre crescimento do rebanho e desmatamento acumulado; dispersão com e sem normalização por área"),
    ("H2", "gold_resumo_municipio", "ranking_desmatamento, participacao_acumulada, top10_desmatamento",
     "Ler participacao_acumulada na posição 10 e comparar com 50%; curva de concentração (Lorenz) e índice de Gini"),
    ("H3", "gold_painel_municipio_ano", "incremento_km2, delta_rebanho_t, delta_rebanho_t1, delta_rebanho_t2",
     "Comparar correlações de incremento_km2 com delta_rebanho em t, t+1 e t+2; regressão em painel com efeito fixo de município"),
]


def main() -> None:
    GOLD.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    criar_tabelas(con)

    for tabela, colunas in DICIONARIO.items():
        reais = [c[0] for c in con.execute(f"DESCRIBE {tabela}").fetchall()]
        documentadas = [c for c in colunas if not c.startswith("_")]
        assert reais == documentadas, f"Dicionário desatualizado em {tabela}: {reais} != {documentadas}"
        destino = GOLD / f"{tabela}.parquet"
        con.execute(f"COPY {tabela} TO '{destino}' (FORMAT parquet)")
        n = con.execute(f"SELECT count(*) FROM {tabela}").fetchone()[0]
        print(f"[gold] {tabela}: {n:,} linhas -> {destino.relative_to(RAIZ)}")

    tipos = {
        (t, c): tipo
        for t in DICIONARIO
        for c, tipo, *_ in con.execute(f"DESCRIBE {t}").fetchall()
    }
    linhas = [
        (t, c, tipos[(t, c)], desc, unid, origem, cols["_grao"])
        for t, cols in DICIONARIO.items()
        for c, v in cols.items() if not c.startswith("_")
        for desc, unid, origem in [v]
    ]
    con.execute("CREATE TABLE dic (tabela VARCHAR, coluna VARCHAR, tipo VARCHAR, descricao VARCHAR, unidade VARCHAR, origem VARCHAR, grao VARCHAR)")
    con.executemany("INSERT INTO dic VALUES (?, ?, ?, ?, ?, ?, ?)", linhas)
    con.execute(f"COPY dic TO '{GOLD / 'dicionario_dados.csv'}' (HEADER, DELIMITER ',')")

    con.execute("CREATE TABLE mapa (hipotese VARCHAR, tabela VARCHAR, colunas VARCHAR, proxima_analise VARCHAR)")
    con.executemany("INSERT INTO mapa VALUES (?, ?, ?, ?)", MAPA_HIPOTESES)
    con.execute(f"COPY mapa TO '{GOLD / 'mapa_hipoteses.csv'}' (HEADER, DELIMITER ',')")
    print("[gold] dicionario_dados.csv e mapa_hipoteses.csv gerados")


if __name__ == "__main__":
    main()
