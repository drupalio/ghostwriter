#!/bin/bash
# El .dmg: la app y un acceso a Aplicaciones, para arrastrar la una sobre el otro. Lo llama construir.sh.
set -euo pipefail
SALIDA="$1"
[ "$(uname -m)" = arm64 ] && CHIP=apple || CHIP=intel

codesign --verify --deep --strict "$SALIDA/app/Ghostwriter.app"
mkdir "$SALIDA/disco"
cp -R "$SALIDA/app/Ghostwriter.app" "$SALIDA/disco/"
ln -s /Applications "$SALIDA/disco/Aplicaciones"
hdiutil create -quiet -volname Ghostwriter -srcfolder "$SALIDA/disco" -format UDZO "$SALIDA/Ghostwriter-mac-$CHIP.dmg"
rm -rf "$SALIDA/disco"
