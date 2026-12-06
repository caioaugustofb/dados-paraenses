"""Camada silver: dados limpos, tipados, em formato longo e com chave harmonizada.

Chave comum entre os datasets: cod_ibge (VARCHAR de 7 digitos) + ano.
As decisoes tomadas aqui estao em docs/decisoes.md.
"""

import json
from pathlib import Path

import duckdb

from bronze import ultima_coleta

RAIZ = Path(__file__).resolve().parents[1]
SILVER = RAIZ / "data" / "silver"

N_MUNICIPIOS_PA = 144


def silver_prodes(con: duckdb.DuckDBPyConnection) -> None:
    bruto = ultima_coleta("prodes")
    # Decisao 4: o arquivo e UTF-8 (nao latin-1).
    con.execute(
        "CREATE OR REPLACE TABLE prodes_bruto AS "
        "SELECT * FROM read_csv(?, header=true, delim=',', encoding='utf-8', all_varchar=true)",
        [str(bruto)],
    )

    # Atributos fixos de cada recorte municipio x bioma.
    con.execute("""
        CREATE OR REPLACE TABLE prodes_municipio_bioma AS
        SELECT
            lpad(trim("CodIbge"), 7, '0')           AS cod_ibge,
            trim("Municipio")                        AS municipio_prodes,
            trim("Bioma")                            AS bioma,
            CAST("AreaKm2" AS DOUBLE)                AS area_km2,
            CAST("Desmatamento2000" AS DOUBLE)       AS desmatamento_ate_2000_km2,
            CAST("NaoFloresta" AS DOUBLE)            AS nao_floresta_km2,
            CAST("Hidrografia" AS DOUBLE)            AS hidrografia_km2
        FROM prodes_bruto
    """)

    # Formato largo (incremento2001..incremento20XX) -> longo (ano, incremento).
    con.execute("""
        CREATE OR REPLACE TABLE prodes_incremento AS
        SELECT
            lpad(trim("CodIbge"), 7, '0')                         AS cod_ibge,
            trim("Bioma")                                          AS bioma,
            CAST(replace(coluna, 'incremento', '') AS INTEGER)     AS ano_prodes,
            CAST(valor AS DOUBLE)                                  AS incremento_km2
        FROM (
            UNPIVOT prodes_bruto
            ON COLUMNS('^incremento[0-9]{4}$')
            INTO NAME coluna VALUE valor
        )
        ORDER BY cod_ibge, bioma, ano_prodes
    """)


def silver_ppm(con: duckdb.DuckDBPyConnection) -> None:
    bruto = ultima_coleta("ppm")
    linhas = json.loads(bruto.read_text(encoding="utf-8"))
    cabecalho, registros = linhas[0], linhas[1:]
    assert cabecalho["V"] == "Valor" and cabecalho["D4N"] == "Tipo de rebanho", "Cabecalho SIDRA mudou"

    con.execute("CREATE OR REPLACE TABLE ppm_bruto (D1C VARCHAR, D1N VARCHAR, D3C VARCHAR, D4N VARCHAR, MN VARCHAR, V VARCHAR)")
    con.executemany(
        "INSERT INTO ppm_bruto VALUES (?, ?, ?, ?, ?, ?)",
        [(r["D1C"], r["D1N"], r["D3C"], r["D4N"], r["MN"], r["V"]) for r in registros],
    )

    # Decisao 6: '-' = zero absoluto (convencao IBGE); '...' = dado nao disponivel -> NULL.
    con.execute("""
        CREATE OR REPLACE TABLE ppm_bovino AS
        SELECT
            lpad(trim(D1C), 7, '0')                        AS cod_ibge,
            regexp_replace(trim(D1N), '\\s*-\\s*PA$', '')   AS municipio,
            CAST(D3C AS INTEGER)                           AS ano,
            CASE
                WHEN V = '-'   THEN 0
                WHEN V = '...' THEN NULL
                ELSE CAST(V AS BIGINT)
            END                                            AS rebanho_bovino,
            CASE
                WHEN V = '-'   THEN 'zero_absoluto'
                WHEN V = '...' THEN 'nao_disponivel'
                ELSE 'informado'
            END                                            AS status_valor
        FROM ppm_bruto
        WHERE D4N = 'Bovino' AND MN = 'Cabeças'
        ORDER BY cod_ibge, ano
    """)

    # Decisao 8: marcar (sem remover) variacoes anuais atipicas.
    con.execute("""
        CREATE OR REPLACE TABLE ppm_bovino AS
        SELECT *,
            rebanho_bovino - lag(rebanho_bovino) OVER w AS _delta,
            COALESCE(
                lag(rebanho_bovino) OVER w >= 1000
                AND (rebanho_bovino >= 2 * lag(rebanho_bovino) OVER w
                     OR rebanho_bovino <= 0.5 * lag(rebanho_bovino) OVER w),
                false
            ) AS flag_variacao_atipica
        FROM ppm_bovino
        WINDOW w AS (PARTITION BY cod_ibge ORDER BY ano)
    """)
    con.execute("ALTER TABLE ppm_bovino DROP COLUMN _delta")


def validar(con: duckdb.DuckDBPyConnection) -> dict:
    """Validacoes de qualidade. Falha (AssertionError) se algo essencial quebrar."""
    q = lambda sql: con.execute(sql).fetchone()[0]
    r = {}

    # Chave IBGE: 7 digitos, prefixo 15 (Para)
    r["prodes_codigos_invalidos"] = q("SELECT count(*) FROM prodes_municipio_bioma WHERE NOT regexp_matches(cod_ibge, '^15[0-9]{5}$')")
    r["ppm_codigos_invalidos"] = q("SELECT count(*) FROM ppm_bovino WHERE NOT regexp_matches(cod_ibge, '^15[0-9]{5}$')")

    # Cobertura
    r["prodes_municipios"] = q("SELECT count(DISTINCT cod_ibge) FROM prodes_municipio_bioma")
    r["ppm_municipios"] = q("SELECT count(DISTINCT cod_ibge) FROM ppm_bovino")
    r["municipios_so_no_prodes"] = q("SELECT count(*) FROM (SELECT DISTINCT cod_ibge FROM prodes_municipio_bioma EXCEPT SELECT DISTINCT cod_ibge FROM ppm_bovino)")
    r["municipios_so_na_ppm"] = q("SELECT count(*) FROM (SELECT DISTINCT cod_ibge FROM ppm_bovino EXCEPT SELECT DISTINCT cod_ibge FROM prodes_municipio_bioma)")

    # Unicidade das chaves
    r["prodes_chaves_duplicadas"] = q("SELECT count(*) FROM (SELECT cod_ibge, bioma, ano_prodes FROM prodes_incremento GROUP BY ALL HAVING count(*) > 1)")
    r["ppm_chaves_duplicadas"] = q("SELECT count(*) FROM (SELECT cod_ibge, ano FROM ppm_bovino GROUP BY ALL HAVING count(*) > 1)")
    r["prodes_municipios_com_2_biomas"] = q("SELECT count(*) FROM (SELECT cod_ibge FROM prodes_municipio_bioma GROUP BY 1 HAVING count(*) > 1)")

    # Valores
    r["prodes_incrementos_nulos"] = q("SELECT count(*) FROM prodes_incremento WHERE incremento_km2 IS NULL")
    r["prodes_incrementos_negativos"] = q("SELECT count(*) FROM prodes_incremento WHERE incremento_km2 < 0")
    r["prodes_anos"] = q("SELECT min(ano_prodes) || '-' || max(ano_prodes) FROM prodes_incremento")
    r["ppm_anos"] = q("SELECT min(ano) || '-' || max(ano) FROM ppm_bovino")
    r["ppm_valores_nao_disponiveis"] = q("SELECT count(*) FROM ppm_bovino WHERE status_valor = 'nao_disponivel'")
    r["ppm_valores_zero_absoluto"] = q("SELECT count(*) FROM ppm_bovino WHERE status_valor = 'zero_absoluto'")
    r["ppm_rebanho_negativo"] = q("SELECT count(*) FROM ppm_bovino WHERE rebanho_bovino < 0")
    r["ppm_variacoes_atipicas"] = q("SELECT count(*) FROM ppm_bovino WHERE flag_variacao_atipica")

    assert r["prodes_codigos_invalidos"] == 0 and r["ppm_codigos_invalidos"] == 0, r
    assert r["prodes_municipios"] == N_MUNICIPIOS_PA == r["ppm_municipios"], r
    assert r["municipios_so_no_prodes"] == 0 and r["municipios_so_na_ppm"] == 0, r
    assert r["prodes_chaves_duplicadas"] == 0 and r["ppm_chaves_duplicadas"] == 0, r
    assert r["prodes_incrementos_nulos"] == 0 and r["prodes_incrementos_negativos"] == 0, r
    assert r["ppm_rebanho_negativo"] == 0, r
    return r


def main() -> None:
    SILVER.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    silver_prodes(con)
    silver_ppm(con)
    resultado = validar(con)

    for tabela in ["prodes_municipio_bioma", "prodes_incremento", "ppm_bovino"]:
        destino = SILVER / f"{tabela}.parquet"
        con.execute(f"COPY {tabela} TO '{destino}' (FORMAT parquet)")
        n = con.execute(f"SELECT count(*) FROM {tabela}").fetchone()[0]
        print(f"[silver] {tabela}: {n:,} linhas -> {destino.relative_to(RAIZ)}")

    (SILVER / "validacoes.json").write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("[silver] validacoes OK:", json.dumps(resultado, ensure_ascii=False))


if __name__ == "__main__":
    main()
