/** Parte un texto en renglones de `ancho` letras. Si no cabe en `renglones`, acaba en puntos suspensivos. */
export function partirTexto(texto, ancho = 24, renglones = 2) {
  const partido = [''];
  for (const palabra of texto.split(' ')) {
    const junto = (partido.at(-1) + ' ' + palabra).trim();
    if (junto.length > ancho && partido.at(-1)) partido.push(palabra.trim());
    else partido[partido.length - 1] = junto;
  }
  if (partido.length <= renglones) return partido;
  const caben = partido.slice(0, renglones);
  caben[renglones - 1] = caben[renglones - 1].slice(0, ancho - 1) + '…';
  return caben;
}
