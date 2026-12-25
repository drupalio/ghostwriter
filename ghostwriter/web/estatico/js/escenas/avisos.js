/** Los avisos de la derecha: contradicciones, huecos y cabos sueltos, y cómo responder a cada uno. */

import { preguntar } from '../base/dialogos.js';
import { $, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { conSuNombre, cuenta, segunGenero } from '../base/genero.js';
import { comillas, entrecomillar, porque } from '../formularios/opciones.js';
import { abrirSaga } from '../historia/abrir.js';
import { actuar, cambiar } from '../historia/cambios.js';
import { ir, irAlTexto } from '../historia/ir.js';
import { darDato, rellenar } from '../historia/tus_datos.js';
import { irAlLibro } from '../saga/senales.js';

const NOMBRES = {
  abierto: 'Sin cerrar',
  choque: 'Contradicción',
  hueco: 'Sin explicar',
  cita: 'Revisar',
  pendiente: 'Pendiente',
  intencional: 'Intencional',
  saga: 'Entre libros',
};
const NADA_QUE_AVISAR = {
  novela: 'Nada que avisar. La historia es coherente con los hechos anotados.',
  ensayo: 'Nada que avisar. Cada cita está en su documento y cada dato lleva su fuente.',
  poema: 'Nada que avisar. Cada verso mide y rima como pide su forma.',
  guion: 'Nada que avisar. Quien habla está en la escena, y la historia es coherente con los hechos anotados.',
  biografia: 'Nada que avisar. Las fechas y las edades cuadran, y todo lo has dicho tú.',
  contrato: 'Nada que avisar. Nombres, fechas y cantidades son los tuyos, y las cláusulas cuadran entre sí.',
  prosa: 'Nada que avisar. Los nombres, fechas y cantidades son los que has dado tú.',
};
/** Hechos que admiten un «porque». */
const SE_EXPLICAN = ['vinculo', 'contradice', 'coge', 'usa', 'da', 'deja', 'muestra', 'ocurre'];

/** Los que tocan a la escena abierta van primero. */
export function pintarAvisos() {
  const tocaAqui = (aviso) => aviso.hechos.some((hecho) => hecho.escena === estado.escena),
    avisos = [...estado.historia.avisos].sort((uno, otro) => tocaAqui(otro) - tocaAqui(uno));
  $('tavisos').textContent = `Avisos (${avisos.length})`;
  $('avisos').replaceChildren(
    ...(avisos.length ? avisos.map(tarjeta) : [el('p', { class: 'dato' }, segunGenero(NADA_QUE_AVISAR))]),
  );
}

const tarjeta = (aviso) =>
  el(
    'div',
    { class: 'aviso ' + aviso.clase },
    el(
      'div',
      { class: 'c' },
      aviso.nombre ?? (aviso.tipo === 'plan' ? 'Por escribir' : NOMBRES[aviso.clase] + detalle(aviso)),
    ),
    el('p', {}, aviso.motivo),
    el('ul', {}, ...aviso.hechos.map((hecho) => el('li', {}, botonDeHecho(hecho)))),
    respuesta(aviso),
  );

function detalle({ clase, tipo, saga_titulo: saga }) {
  if (clase === 'choque') return ` de ${tipo}`;
  return clase === 'saga' && saga ? ` · ${saga}` : '';
}

const botonDeHecho = ({ escena, linea, frase, sitio }) =>
  el(
    'button',
    { onclick: () => (sitio ? irAlTexto(escena, sitio) : ir(escena, linea)) },
    (escena ? conSuNombre(`Escena ${escena}: `) : cuenta() ? 'Fichas: ' : '') + frase,
  );

/** Lo que se puede hacer con el aviso, si se puede hacer algo. */
function respuesta(aviso) {
  const boton = (texto, onclick, title) => el('button', { title, onclick }, texto);
  if (aviso.que in DE_TUS_DATOS) return DE_TUS_DATOS[aviso.que](aviso, boton);
  if (!cuenta()) return null; // se arregla en el texto o en «Fuentes»
  if (aviso.va)
    return boton(`Ver en el libro ${aviso.va.numero}`, () => irAlLibro(aviso.va), `Abre «${aviso.va.titulo}» ahí`);
  if (aviso.clase === 'saga' && aviso.saga) {
    const punto = aviso.escena && aviso.libro ? `escena:L${aviso.libro}-${aviso.escena}` : null;
    return boton(
      'Ver en la saga',
      () => abrirSaga(aviso.saga, punto),
      'Abre la saga en el grafo, con todos sus libros',
    );
  }
  if (aviso.clase === 'choque' && aviso.escena) return boton('Es intencional…', () => marcarIntencional(aviso));
  if (aviso.clase === 'hueco' && SE_EXPLICAN.includes(hechoDe(aviso)?.verbo))
    return boton('Explicar…', () => explicar(aviso));
  if (aviso.clase === 'abierto') return boton('Es a propósito…', () => dejarAbierto(aviso));
  return null;
}

/** Lo que contesta el autor de una carta o un manual cuando el texto dice algo que no ha dicho él, o le falta algo. */
const DE_TUS_DATOS = {
  'no lo has dicho': ({ hechos }, boton) =>
    boton('Es correcto', () => darPorBueno(sinComillas(hechos[0].frase)), 'Pasa a «Tus datos» y deja de avisar'),
  'por comprobar': ({ cosas }, boton) =>
    boton('Ya está comprobado', () => darPorBueno(cosas.join('; ')), 'Pasa a «Tus datos» y deja de avisar'),
  'por rellenar': ({ cosas: [hueco] }, boton) => boton('Rellenar…', () => pedirLoQueFalta(hueco)),
};

const darPorBueno = (dicho) => darDato(`Comprobado: ${dicho}`);
const sinComillas = (frase) => frase.replace(/^«|»$/g, '');

async function pedirLoQueFalta(hueco) {
  const campo = el('input', { required: true }),
    acepta = await preguntar('Rellenar el hueco', 'Ponerlo en el texto', el('label', {}, hueco, campo));
  if (acepta && campo.value.trim()) rellenar(hueco, campo.value.trim());
}

/** El hecho de la historia del que habla el aviso. */
const hechoDe = (aviso) => estado.historia.hechos.find((hecho) => hecho.linea === aviso.hechos[0].linea);

/** Pregunta el motivo. Contesta null si se cancela o se deja en blanco. */
async function pedirMotivo(aviso, titulo, aceptar, etiqueta, ejemplo) {
  const campo = el('input', { required: true, placeholder: ejemplo }),
    acepta = await preguntar(titulo, aceptar, el('p', {}, aviso.motivo), el('label', {}, etiqueta, campo));
  return (acepta && campo.value.trim()) || null;
}

/** Añade algo al hecho sin meterlo en la cita ni en el comentario. */
function completar(hecho, extra) {
  const [, dicho, cita, comentario] = /^((?:"[^"]*"|[^"#|])*)(\|\s*"[^"]*")?\s*(#.*)?$/.exec(hecho.crudo),
    partes = [dicho.trim() + extra, cita, comentario, hecho.duda ? '#?' : ''];
  actuar(hecho, 'editar', partes.filter(Boolean).join(' '));
}

async function explicar(aviso) {
  const hecho = hechoDe(aviso),
    motivo = await pedirMotivo(aviso, 'Explicar', 'Guardar', 'Porque…', 'descubre que le mintió');
  if (motivo) completar(hecho, porque(motivo));
}

async function marcarIntencional(aviso) {
  const titulo = 'Marcar como intencional',
    motivo = await pedirMotivo(aviso, titulo, 'Marcar', 'Motivo', 'Marta está soñando');
  if (motivo)
    cambiar({ accion: 'anadir', escena: aviso.escena, texto: `intencional ${aviso.tipo} "${comillas(motivo)}"` });
}

async function dejarAbierto(aviso) {
  const hecho = hechoDe(aviso);
  if (hecho.verbo === 'ocurre') return explicarQueNoPase(aviso, hecho);
  const esDeFicha = ['hilo', 'secreto'].includes(hecho.verbo),
    ficha = esDeFicha
      ? hecho
      : estado.historia.hechos.find((otro) => otro.verbo === 'hilo' && otro.args[0] === hecho.args[0]);
  const titulo = 'Dejarlo sin cerrar a propósito',
    motivo = await pedirMotivo(aviso, titulo, 'Guardar', 'Motivo', 'se resuelve en el segundo libro');
  if (motivo) completar(ficha, ` abierto "${comillas(motivo)}"`);
}

/** Una regla del mundo dice que algo tenía que pasar y no pasa. */
async function explicarQueNoPase(aviso, hecho) {
  const { momentos, posibles } = estado.historia,
    esperado = momentos
      .at(-1)
      .predicciones.find(
        ({ linea, seguro, suceso }) =>
          linea === hecho.linea && seguro && aviso.motivo.includes(`«${posibles[suceso]}»`),
      ),
    motivo = await pedirMotivo(aviso, 'Por qué no pasa', 'Guardar', 'Porque…', 'llevaba puesto el amuleto');
  if (!motivo) return;
  const aQuien = esperado.quien ? ' ' + entrecomillar(esperado.quien) : '',
    texto = `evita ${entrecomillar(esperado.suceso)}${aQuien}${porque(motivo)}`;
  cambiar({ accion: 'anadir', escena: hecho.escena, texto });
}
