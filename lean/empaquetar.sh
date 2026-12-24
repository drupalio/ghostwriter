#!/bin/bash
# Compila el validador y lo deja en lean/bin, que es de donde lo coge Ghostwriter. Hace falta Lean (ver MOTORES.md) y solo
# si se cambia algo de esta carpeta: `fuentes.sha256` dice de qué código salió, y una prueba avisa si se queda atrás.
set -e
export LC_ALL=C MACOSX_DEPLOYMENT_TARGET=15.0
cd "$(dirname "$0")"
LAKE="${LAKE:-lake}"
PYTHON="${PYTHON:-python3}"
SISTEMA="$("$PYTHON" -c 'import platform; print(f"{platform.system()}-{platform.machine()}".lower(), end="")')"
"$LAKE" build
mkdir -p "bin/$SISTEMA"
for programa in .lake/build/bin/ghostwriter-lean*; do
  case "$programa" in *.exe | */ghostwriter-lean) ;; *) continue ;; esac
  destino="bin/$SISTEMA/$(basename "$programa")"
  rm -f "$destino"
  cp "$programa" "$destino"
  strip -x "$destino" 2>/dev/null || true
done
HUELLA='import hashlib, sys; sys.stdout.buffer.write(hashlib.sha256(sys.stdin.buffer.read()).hexdigest().encode() + b"\n")'
cat Ghostwriter/*.lean Ghostwriter.lean Main.lean lakefile.toml lean-toolchain | "$PYTHON" -c "$HUELLA" >"bin/$SISTEMA/fuentes.sha256"
ls -lh "bin/$SISTEMA"
