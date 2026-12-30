#!/bin/bash
# Construye el instalador de este sistema en empaquetar/salida. En Windows, con Git Bash.
# Antes, una vez: python -m pip install -r empaquetar/requisitos.txt
# GitHub lo hace para todos los sistemas: .github/workflows/instaladores.yml
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3}"
SALIDA="$PWD/salida"

rm -rf "$SALIDA"
"$PYTHON" -m PyInstaller --noconfirm --clean --log-level WARN --distpath salida/app --workpath salida/obra ghostwriter.spec
VERSION="$("$PYTHON" -c 'import sys; sys.path.insert(0, ".."); import ghostwriter; print(ghostwriter.VERSION)' | tr -d '\r')"

case "$(uname -s)" in
  Darwin) ./mac.sh "$SALIDA" ;;
  Linux) ./linux.sh "$SALIDA" "$VERSION" ;;
  MINGW* | MSYS*) MSYS_NO_PATHCONV=1 "/c/Program Files (x86)/Inno Setup 6/ISCC.exe" /Qp "/DVersion=$VERSION" windows.iss ;;
esac
rm -rf "$SALIDA/obra"
ls -lh "$SALIDA"
