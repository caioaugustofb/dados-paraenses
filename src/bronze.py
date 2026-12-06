"""Camada bronze: baixa os dados como vieram da fonte, sem alteracao.

Cada coleta fica em data/bronze/<fonte>/<data-da-coleta>/ com o arquivo bruto
e um metadata.json (url, data/hora, formato, tamanho, sha256).
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parents[1]
BRONZE = RAIZ / "data" / "bronze"

# Parametros fixos para que a reexecucao chegue na mesma gold.
# PRODES: tabela municipal do PRODES Digital (INPE). O parametro "ano" escolhe
# a edicao da tabela; a de 2024 traz os incrementos de 2001 a 2024.
PRODES_ANO_EDICAO = 2024
# PPM: rebanho bovino (c79/2670), variavel efetivo dos rebanhos (v/105),
# todos os municipios do Para (n6 in n3 15). Vai ate 2025 para permitir as
# defasagens t+1 e t+2 da H3 sobre o desmatamento de 2023.
PPM_PERIODO = "2007-2025"

FONTES = {
    "prodes": {
        "orgao": "INPE - PRODES Digital (tabela municipal)",
        "url": (
            "http://www.dpi.inpe.br/prodesdigital/tabelatxt.php"
            f"?ano={PRODES_ANO_EDICAO}&estado=PA&ordem=MUNICIPIO&type=tabela&output=txt"
        ),
        "arquivo": f"prodes_municipal_PA_edicao{PRODES_ANO_EDICAO}.csv",
        "formato": "text/csv (UTF-8, separador virgula, formato largo: uma coluna por ano)",
        "licenca": "CC BY-SA 4.0 (TerraBrasilis/INPE)",
    },
    "ppm": {
        "orgao": "IBGE - Pesquisa da Pecuaria Municipal, tabela SIDRA 3939",
        "url": (
            "https://apisidra.ibge.gov.br/values/t/3939/n6/in%20n3%2015"
            f"/v/105/p/{PPM_PERIODO}/c79/2670"
        ),
        "arquivo": f"ppm_3939_bovino_PA_{PPM_PERIODO}.json",
        "formato": "application/json (API SIDRA; primeira linha e o cabecalho)",
        "licenca": "Dados publicos do IBGE, uso livre com citacao da fonte",
    },
}


def coletar(nome: str, fonte: dict) -> Path:
    agora = datetime.now(timezone.utc)
    destino = BRONZE / nome / agora.strftime("%Y-%m-%d")
    destino.mkdir(parents=True, exist_ok=True)

    resp = requests.get(fonte["url"], timeout=120)
    resp.raise_for_status()
    conteudo = resp.content

    arquivo = destino / fonte["arquivo"]
    arquivo.write_bytes(conteudo)

    metadata = {
        "fonte": nome,
        "orgao": fonte["orgao"],
        "url": fonte["url"],
        "coletado_em_utc": agora.isoformat(timespec="seconds"),
        "arquivo": fonte["arquivo"],
        "formato": fonte["formato"],
        "licenca": fonte["licenca"],
        "bytes": len(conteudo),
        "sha256": hashlib.sha256(conteudo).hexdigest(),
    }
    (destino / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[bronze] {nome}: {len(conteudo):,} bytes -> {arquivo.relative_to(RAIZ)}")
    return arquivo


def ultima_coleta(nome: str) -> Path:
    """Retorna o arquivo bruto da coleta mais recente de uma fonte."""
    pastas = sorted(p for p in (BRONZE / nome).iterdir() if p.is_dir())
    if not pastas:
        raise FileNotFoundError(f"Nenhuma coleta encontrada para '{nome}'. Rode a bronze.")
    pasta = pastas[-1]
    meta = json.loads((pasta / "metadata.json").read_text(encoding="utf-8"))
    return pasta / meta["arquivo"]


def main() -> None:
    for nome, fonte in FONTES.items():
        coletar(nome, fonte)


if __name__ == "__main__":
    main()
