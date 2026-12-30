"""El texto de una versión en GitHub: sus novedades y cómo se instala.

python empaquetar/notas.py 2.1.0
"""

import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def notas(version):
    novedades = (AQUI.parent / "NOVEDADES.md").read_text(encoding="utf-8")
    suyas = re.search(rf"^## {re.escape(version)}\n(.*?)(?=^## |\Z)", novedades, re.M | re.S)
    if not suyas:
        raise SystemExit(f"NOVEDADES.md no dice nada de la {version}")
    # GitHub respeta los saltos de línea en una versión: cada punto, en una sola.
    return re.sub(r"\n +", " ", suyas[1].strip()) + "\n\n" + (AQUI / "como-instalar.md").read_text(encoding="utf-8")


if __name__ == "__main__":
    print(notas(sys.argv[1]))
