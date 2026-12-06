"""Reexecuta o pipeline do zero: bronze -> silver -> gold -> notebook da gold.

Uso:
    python3 run.py                # tudo, incluindo a coleta
    python3 run.py --sem-coleta   # reaproveita a ultima coleta da bronze
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "src"))

import bronze  # noqa: E402
import gold  # noqa: E402
import silver  # noqa: E402


def executar_notebook() -> None:
    import nbformat
    from nbclient import NotebookClient

    caminho = RAIZ / "notebooks" / "gold.ipynb"
    nb = nbformat.read(caminho, as_version=4)
    NotebookClient(nb, timeout=300, kernel_name="python3",
                   resources={"metadata": {"path": str(caminho.parent)}}).execute()
    nbformat.write(nb, caminho)
    print(f"[notebook] executado -> {caminho.relative_to(RAIZ)}")


def main() -> None:
    if "--sem-coleta" not in sys.argv:
        bronze.main()
    silver.main()
    gold.main()
    executar_notebook()


if __name__ == "__main__":
    main()
