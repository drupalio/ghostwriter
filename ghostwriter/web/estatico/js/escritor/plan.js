/** El plan que propone la IA: se lee como una ficha del libro y se corrige en el sitio. */

import { el } from '../base/dom.js';
import { campo, confirmarDescarte, lasDudas, losProblemas, pieDeDecidir } from './decidir.js';

/**
 * `cambios.plan`: el plan con lo que el autor acaba de tocar. `corregir({ plan })` lo guarda y `hacer(accion, datos)`
 * hace lo que decida. `conCapitulos`: si salen sus títulos; un relato no los tiene.
 */
export function pintarPlan({ plan, problemas, dudas }, cambios, { hacer, corregir }, { conCapitulos = true } = {}) {
  const mio = cambios.plan ?? structuredClone(plan),
    capitulos = mio.capitulos ?? [];
  let numero = 0;
  return [
    el(
      'div',
      { oninput: () => corregir({ plan: mio }) },
      el('h1', {}, `El plan de «${mio.titulo}»`),
      el(
        'p',
        { class: 'es-nota' },
        'Lee y corrige lo que quieras. Al aprobarlo, sus fichas y escenas pasan a tu historia.',
      ),
      ...losProblemas(problemas),
      ...lasDudas(dudas),
      ...seccion('Dónde y cuándo', mio.mundo ? [el('li', {}, campo(mio, 'mundo', 'Dónde y cuándo pasa'))] : []),
      ...seccion('Quién sale', (mio.personajes ?? []).map(unPersonaje)),
      ...seccion('Lo que se oculta', (mio.secretos ?? []).map(unSecreto)),
      ...seccion('Lo que el lector se pregunta', (mio.preguntas ?? []).map(unaPregunta)),
      ...seccion('Lo que pasó antes', (mio.antes_del_libro ?? []).map(unSuceso)),
      ...seccion('Lo que no cambia en todo el libro', (mio.no_cambia ?? []).map(unDetalle)),
      el('h2', {}, 'Qué pasa'),
      ...capitulos.flatMap(({ titulo, escenas }) => [
        conCapitulos ? el('h3', {}, titulo) : null,
        ...(escenas ?? []).map((escena) => unaEscena(escena, ++numero, mio)),
      ]),
    ),
    pieDeDecidir({
      aprobar: problemas.length ? 'Aprobarlo así y empezar' : 'Aprobar y empezar a escribir',
      alAprobar: () => hacer('aprobar', { aunque_choque: problemas.length > 0 }),
      ejemplo: 'Qué cambiarías: «que no muera nadie», «más misterio al principio»…',
      alPedir: (peticion) => hacer('cambiar', { peticion }),
      otra: 'Otro plan',
      alOtra: () => hacer('rehacer'),
      alDescartar: () => confirmarDescarte(hacer, 'El plan se borra. Tu idea se queda.'),
    }),
  ];
}

const seccion = (titulo, filas) =>
  filas.length ? [el('h2', {}, titulo), el('ul', { class: 'es-fichas' }, ...filas)] : [];

function unPersonaje(personaje) {
  const { nombre, nace, deseo, miedo } = personaje;
  return el(
    'li',
    {},
    el('b', {}, nombre),
    nace ? el('small', {}, ` nace en ${nace}`) : null,
    campo(personaje, 'quien_es', `Quién es ${nombre}`),
    el(
      'small',
      {},
      [deseo && `Quiere ${minuscula(deseo)}`, miedo && `Teme ${minuscula(miedo)}`].filter(Boolean).join('. '),
    ),
  );
}

const unSecreto = ({ que, lo_saben_al_empezar: saben }) =>
  el(
    'li',
    {},
    mayuscula(que),
    el('small', {}, saben?.length ? ` · lo sabe al empezar: ${saben.join(', ')}` : ' · no lo sabe nadie al empezar'),
  );

/** Con su respuesta, que es a donde va el libro: el autor la puede cambiar antes de que se escriba nada. */
const unaPregunta = (una) =>
  el(
    'li',
    {},
    una.pregunta,
    'respuesta' in una ? campo(una, 'respuesta', `Lo que se acaba sabiendo de «${una.pregunta}»`) : null,
  );

const unSuceso = (suceso) =>
  el('li', {}, el('small', {}, conFecha(suceso.fecha)), campo(suceso, 'que', `Qué pasó el ${suceso.fecha}`));

const unDetalle = (detalle) =>
  el(
    'li',
    {},
    el('small', {}, `${detalle.de}, ${detalle.que}`),
    campo(detalle, 'es', `${detalle.que}, de ${detalle.de}`),
  );

function unaEscena(escena, numero, plan) {
  const { titulo, fecha, hora, lugar, presentes } = escena;
  return el(
    'section',
    { class: 'es-escena' },
    el(
      'div',
      { class: 'es-titulo' },
      el('span', {}, `${numero}.`),
      campo(escena, 'titulo', `Título de la escena ${numero}`),
    ),
    el('small', {}, [conFecha(fecha, hora), lugar, presentes?.join(', ')].filter(Boolean).join(' · ')),
    campo(escena, 'que_pasa', `Qué pasa en «${titulo}»`),
    ...(escena.mientras ? [el('small', {}, 'Mientras'), campo(escena, 'mientras', `Mientras, en «${titulo}»`)] : []),
    ...loQueCambia(escena, plan),
  );
}

function loQueCambia({ plantea, responde, revelaciones, descubrimientos, objetos, muertes }, plan) {
  const de = (lista, clave, texto) => lista?.find((ficha) => ficha.clave === clave)?.[texto] ?? clave,
    pregunta = (clave) => de(plan.preguntas, clave, 'pregunta'),
    secreto = (clave) => minuscula(de(plan.secretos, clave, 'que')),
    frases = [
      ...(plantea ?? []).map((clave) => `Se plantea: ${pregunta(clave)}`),
      ...(responde ?? []).map((clave) => `Se responde: ${pregunta(clave)}`),
      ...(descubrimientos ?? []).map((uno) => `${uno.quien} descubre que ${secreto(uno.secreto)}`),
      ...(revelaciones ?? []).map((una) => `${una.quien} le cuenta a ${una.a} que ${secreto(una.secreto)}`),
      ...(objetos ?? []).map((objeto) => conObjeto(objeto, de(plan.objetos, objeto.objeto, 'que_es'))),
      ...(muertes ?? []).map((quien) => `${quien} muere`),
    ];
  return frases.length ? [el('ul', { class: 'es-hechos' }, ...frases.map((frase) => el('li', {}, frase)))] : [];
}

const conObjeto = ({ quien, accion, a }, que) =>
  ({
    muestra: `Se ve ${que}`,
    destruye: `Se destruye ${que}`,
    da: `${quien} le da a ${a} ${que}`,
  })[accion] ?? `${quien} ${accion} ${que}`;

const mayuscula = (texto) => texto.charAt(0).toUpperCase() + texto.slice(1);

/** «Encontrar a su hermano» → «encontrar a su hermano», pero «Elena miente» se queda. */
const minuscula = (texto) =>
  /^(El|La|Los|Las|Un|Una|Su|Sus|Que|No|Se|Ser|A|Al|En|De|[A-ZÁÉÍÓÚ][a-záéíóúñ]+[aei]r(se|lo|la|le)?)\b/.test(texto)
    ? texto[0].toLowerCase() + texto.slice(1)
    : texto;

function conFecha(fecha, hora) {
  const dia = new Date(`${fecha}T12:00`);
  if (isNaN(dia)) return fecha;
  return dia.toLocaleDateString('es', { day: 'numeric', month: 'long', year: 'numeric' }) + (hora ? `, ${hora}` : '');
}
