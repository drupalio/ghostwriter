#!/bin/bash
# Lo que hace la Ghostwriter.app que crea instalar.command. La carpeta de los textos, arrancar una sola vez y abrir la
# página lo hace ghostwriter/terminal/escritorio.py, igual que en la app que se descarga.
GW="@GW@"
[ -x "$GW/.venv/bin/python" ] || GW="$(cd "$(dirname "$0")/../../.." && pwd)"
if [ ! -x "$GW/.venv/bin/python" ]; then
  osascript -e 'display alert "Ghostwriter" message "Falta instalarlo: abre instalar.command en la carpeta de Ghostwriter." as critical' >/dev/null
  exit 1
fi
cd "$GW" && exec .venv/bin/python -m ghostwriter escritorio
