/**
 * Lo que pasa en la página y le interesa a más de un módulo. Quien lo provoca no sabe quién escucha.
 *
 * guardado: la historia ha cambiado en el disco.
 * evaluado: ha acabado una evaluación, bien o mal.
 * escribiendo: la IA que escribe ha dado un paso, o ha acabado.
 * poner a prueba: el autor quiere que la IA intente refutar su texto.
 * comprobado: el núcleo ha contestado sobre lo escrito en el Editor.
 * otro texto: en el Editor se pasa del manuscrito a las fichas, o al revés.
 * cursor: un botón ha llevado el cursor del Editor a otro sitio.
 * falta la ia: se le ha pedido algo a la IA de este equipo, y no está Ollama o no está el modelo.
 * otro panel: en el panel de la derecha se piden las rimas, el análisis o lo de antes.
 */

const oyentes = {};

export function escuchar(suceso, hacer) {
  (oyentes[suceso] ??= []).push(hacer);
}

export function anunciar(suceso) {
  for (const hacer of oyentes[suceso] || []) hacer();
}
