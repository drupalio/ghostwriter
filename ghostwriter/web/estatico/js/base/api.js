import { anunciar } from './sucesos.js';

/** Pide algo al programa. Con datos, es un cambio; sin ellos, una consulta. Falla con el motivo que dé el programa. */
export async function api(ruta, datos) {
  let respuesta;
  try {
    respuesta = await fetch(
      '/api/' + ruta,
      datos ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(datos) } : {},
    );
  } catch {
    throw Error('Ghostwriter no responde. Vuelve a abrirlo.');
  }
  const contenido = await respuesta.json();
  if (contenido.falta === 'ia') anunciar('falta la ia');
  if (!respuesta.ok) throw Error(contenido.error);
  return contenido;
}
