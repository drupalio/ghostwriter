#!/bin/bash
# Un .deb para Ubuntu, Debian y Mint, y un .tar.gz para los demás. Lo llama construir.sh.
set -euo pipefail
SALIDA="$1" VERSION="$2"
CHIP="$(dpkg --print-architecture)" # amd64 o arm64
DEB="$SALIDA/deb"

tar -czf "$SALIDA/Ghostwriter-linux-$CHIP.tar.gz" -C "$SALIDA/app" Ghostwriter

mkdir -p "$DEB/DEBIAN" "$DEB/opt" "$DEB/usr/bin" "$DEB/usr/share/applications" "$DEB/usr/share/pixmaps"
cp -R "$SALIDA/app/Ghostwriter" "$DEB/opt/ghostwriter"
ln -s /opt/ghostwriter/ghostwriter "$DEB/usr/bin/ghostwriter"
cp ../icono.png "$DEB/usr/share/pixmaps/ghostwriter.png"
cat >"$DEB/usr/share/applications/ghostwriter.desktop" <<ESCRITORIO
[Desktop Entry]
Type=Application
Name=Ghostwriter
Comment=Escribe cualquier texto con la IA de tu equipo, y comprueba que no se contradiga
Exec=/opt/ghostwriter/ghostwriter
Icon=ghostwriter
Categories=Office;WordProcessor;
ESCRITORIO
# git guarda las versiones y poppler-utils lee los PDF: sin ellos funciona todo lo demás.
cat >"$DEB/DEBIAN/control" <<CONTROL
Package: ghostwriter
Version: $VERSION
Architecture: $CHIP
Maintainer: Ghostwriter <https://github.com/drupalio/ghostwriter>
Homepage: https://github.com/drupalio/ghostwriter
Depends: libc6 (>= $(ldd --version | sed -n '1s/.* //p')), xdg-utils
Recommends: git, poppler-utils
Section: editors
Priority: optional
Description: Escribe cualquier texto con la IA de tu equipo
 Comprueba que lo escrito no se contradiga, y ayuda a escribirlo. Nada sale de tu ordenador.
CONTROL
dpkg-deb --root-owner-group --build "$DEB" "$SALIDA/Ghostwriter-linux-$CHIP.deb" >/dev/null
rm -rf "$DEB"
