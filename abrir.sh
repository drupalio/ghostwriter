#!/bin/bash
# Lo que hace Ghostwriter.app: arranca el programa si no está en marcha y abre la página.
# El programa se cierra solo unos minutos después de cerrar la página.
GW="@GW@"
[ -x "$GW/.venv/bin/python" ] || GW="$(cd "$(dirname "$0")/../../.." && pwd)"
PUERTO="${GHOSTWRITER_PUERTO:-8420}"
HISTORIAS="$HOME/Documents/Ghostwriter"
REGISTRO="$HOME/Library/Logs/Ghostwriter.log"
URL="http://127.0.0.1:$PUERTO"
aviso() { osascript -e "display alert \"Ghostwriter\" message \"$1\" as critical" >/dev/null; exit 1; }

[ -x "$GW/.venv/bin/python" ] || aviso "Falta instalarlo: abre instalar.command en la carpeta de Ghostwriter."
if [ ! -d "$HISTORIAS" ]; then
  mkdir -p "$HISTORIAS" || aviso "No puedo crear la carpeta Documentos/Ghostwriter."
  cp "$GW/valdemora.md" "$GW/valdemora.ghost" "$HISTORIAS/" 2>/dev/null
fi
if ! curl -s -m 2 "$URL/api/archivos" >/dev/null; then
  mkdir -p "$(dirname "$REGISTRO")"
  nohup "$GW/.venv/bin/python" "$GW/interfaz.py" "$HISTORIAS" --puerto "$PUERTO" --cerrar-solo >"$REGISTRO" 2>&1 &
  pid=$!
  for i in $(seq 1 50); do
    curl -s -m 1 "$URL/api/archivos" >/dev/null && break
    kill -0 $pid 2>/dev/null || aviso "No se pudo arrancar. Detalles en Registros/Ghostwriter.log (app Consola)."
    sleep 0.2
  done
fi
open "http://localhost:$PUERTO"
