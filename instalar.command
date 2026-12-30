#!/bin/bash
# Instala Ghostwriter desde el código en este Mac: dependencias, la app Ghostwriter.app y, si quieres, los modelos de IA.
# Para usarlo sin más, es más fácil el .dmg de https://github.com/drupalio/ghostwriter/releases/latest
# Se puede repetir sin miedo: arregla lo que falte y deja tus historias como estaban.
set -e
cd "$(dirname "$0")"
GW="$(pwd)"
MODELO="qwen3:8b"
ESCRITOR="gemma4:12b-it-qat"  # escribe mejor; pide 16 GB de memoria
echo "== Ghostwriter: instalación =="

# 1. Python 3.9 o más nuevo (macOS lo trae con las herramientas de línea de comandos).
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  p="$(command -v $c || true)"
  [ -z "$p" ] && continue
  if [ "$p" = /usr/bin/python3 ] && ! xcode-select -p >/dev/null 2>&1; then continue; fi
  if "$p" -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then PY="$p"; break; fi
done
if [ -z "$PY" ]; then
  echo "Falta Python. Instálalo con:  xcode-select --install   (o desde python.org) y vuelve a abrir este instalador."
  exit 1
fi
echo "Python: $("$PY" --version) ($PY)"

# 2. Entorno propio con sus dependencias.
if [ ! -x .venv/bin/python ] || ! .venv/bin/python -c 'pass' 2>/dev/null; then
  rm -rf .venv
  "$PY" -m venv .venv
fi
.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
.venv/bin/python -c 'import z3, ghostwriter.web.servidor' && echo "Dependencias: bien"

# 3. El validador de Lean, que viene compilado. Si se bajó con el navegador, macOS lo retiene hasta que se le dé permiso.
VALIDADOR="lean/bin/darwin-$(uname -m)/ghostwriter-lean"
if [ ! -f "$VALIDADOR" ]; then
  echo "Validador: no viene compilado para este Mac (ver MOTORES.md). Ghostwriter funciona sin él."
else
  chmod +x "$VALIDADOR"
  if xattr -p com.apple.quarantine "$VALIDADOR" >/dev/null 2>&1; then
    echo "macOS retiene el validador de Lean porque se descargó de internet y no lleva firma de Apple."
    read -r -p "    ¿Permito que se ejecute? Solo ese archivo: $VALIDADOR [s/N] " r || r=""
    if [[ "$r" =~ ^[sS] ]]; then xattr -d com.apple.quarantine "$VALIDADOR"; else chmod -x "$VALIDADOR"; fi
  fi
  if [ -x "$VALIDADOR" ] && "$VALIDADOR" </dev/null 2>&1 | grep -q "no entiendo la petición"; then
    echo "Validador: bien"
  else
    echo "Validador: sin usar. Ghostwriter funciona sin él, y el informe dirá «sin comprobar»."
  fi
fi

# 4. La app, con la ruta de esta carpeta dentro.
VERSION="$(.venv/bin/python -c 'import ghostwriter; print(ghostwriter.VERSION)')"
APP="$GW/Ghostwriter.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp icono.icns "$APP/Contents/Resources/icono.icns"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Ghostwriter</string>
  <key>CFBundleDisplayName</key><string>Ghostwriter</string>
  <key>CFBundleIdentifier</key><string>local.ghostwriter</string>
  <key>CFBundleExecutable</key><string>Ghostwriter</string>
  <key>CFBundleIconFile</key><string>icono</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
sed "s|@GW@|$GW|" abrir.sh > "$APP/Contents/MacOS/Ghostwriter"
chmod +x "$APP/Contents/MacOS/Ghostwriter"
echo "App: $APP"

# 5. La IA (opcional): Ollama y los modelos.
ofrecer() {  # modelo, cuánto ocupa, para qué
  if "$OLLAMA" list 2>/dev/null | awk '{print $1}' | grep -qx "$1"; then
    echo "IA: el modelo $1, listo"
  else
    read -r -p "IA: el modelo $1 $3. Ocupa $2. ¿Lo descargo ahora? [s/N] " r || r=""
    if [[ "$r" =~ ^[sS] ]]; then "$OLLAMA" pull "$1"; else echo "    Cuando quieras: ollama pull $1"; fi
  fi
}
OLLAMA="$(command -v ollama || true)"
[ -z "$OLLAMA" ] && [ -x /Applications/Ollama.app/Contents/Resources/ollama ] && OLLAMA=/Applications/Ollama.app/Contents/Resources/ollama
if [ -z "$OLLAMA" ]; then
  echo "IA: falta Ollama. Ghostwriter funciona sin él, pero para los botones «con IA» instálalo desde https://ollama.com"
  echo "    y vuelve a abrir este instalador para descargar los modelos."
else
  if ! curl -s -m 2 http://localhost:11434/api/tags >/dev/null; then
    open -a Ollama 2>/dev/null || ("$OLLAMA" serve >/dev/null 2>&1 &)
    for i in $(seq 1 30); do curl -s -m 1 http://localhost:11434/api/tags >/dev/null && break; sleep 1; done
  fi
  ofrecer "$MODELO" "unos 5 GB" "hace falta para los botones «con IA»"
  if [ "$(sysctl -n hw.memsize)" -ge 17179869184 ]; then ofrecer "$ESCRITOR" "unos 7 GB" "es opcional y escribe mejor"; fi
fi

echo
echo "Listo. Abre Ghostwriter.app (puedes arrastrarla a Aplicaciones o al Dock)."
echo "Tus historias se guardan en Documentos/Ghostwriter."
