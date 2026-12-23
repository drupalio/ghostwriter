/** La ficha del personaje elegido, a la derecha: su psique, sus vínculos y todo lo que se dice de él. */

import { $, el } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { hechoNuevo } from '../formularios/formulario.js';
import { TIPO } from '../formularios/opciones.js';
import { FICHA } from '../formularios/tablas.js';
import { ir } from '../historia/ir.js';
import { decirVinculo, psiqueEn, vinculoEn } from '../historia/momento.js';

const APARTADOS = [
  { titulo: 'Relaciones', verbos: ['relacion'] },
  { titulo: 'Edades', verbos: ['edad'] },
  { titulo: 'Es la misma persona que…', verbos: ['mismo'] },
  { titulo: 'Secretos', verbos: ['sabe', 'descubre', 'menciona', 'revela', 'version', 'soliloquio', 'aparte'] },
];

/** En estos hechos, además de quien los hace, hay otras personas: desde qué palabra. */
const OTRAS_PERSONAS = {
  revela: (args) => args.slice(3),
  version: (args) => args.slice(4),
  mismo: (args) => [args[1]],
  relacion: (args) => [args[2]],
};

const esSuyo = ({ verbo, args }) =>
  args[0] === estado.personaje || !!OTRAS_PERSONAS[verbo]?.(args).includes(estado.personaje);

export function pintarFicha(personajes, momento) {
  const { hechos, escenas, avisos } = estado.historia,
    yo = estado.personaje,
    otro = personajes.find((personaje) => personaje !== yo),
    nace = hechos.find((hecho) => hecho.verbo === 'personaje' && hecho.args[0] === yo)?.args[2];
  $('ficha').replaceChildren(
    el('h1', {}, yo),
    el('p', { class: 'dato', style: 'margin:0' }, nace ? `Nace: ${nace}` : 'Sin fecha de nacimiento'),
    el('h2', {}, 'Psique'),
    suPsique(momento),
    el(
      'div',
      { class: 'acciones' },
      el('button', { onclick: () => hechoNuevo(FICHA, 'Psique', [yo]) }, 'Añadir a su psique…'),
    ),
    el('h2', {}, 'Vínculos'),
    susVinculos(personajes, momento),
    el(
      'div',
      { class: 'acciones' },
      el('button', { onclick: () => hechoNuevo(FICHA, 'Vínculo', [yo, otro]) }, 'Añadir vínculo…'),
      el('button', { onclick: () => hechoNuevo(FICHA, 'Relación', [yo, null, otro]) }, 'Añadir relación…'),
    ),
    ...APARTADOS.flatMap(({ titulo, verbos }) =>
      apartado(
        titulo,
        hechos.filter((hecho) => verbos.includes(hecho.verbo) && esSuyo(hecho)),
        ({ escena, frase }) => (escena ? `Escena ${escena}: ${frase}` : frase),
      ),
    ),
    ...apartado(
      'Aparece en',
      escenas.filter((escena) => escena.presentes.includes(yo)).map((escena) => ({ ...escena, escena: escena.id })),
      ({ id, titulo, lugar }) => `${id}. ${titulo}${lugar ? ', ' + lugar : ''}`,
    ),
    ...apartado(
      'Contradicciones',
      avisos
        .filter((aviso) => aviso.clase === 'choque' && aviso.motivo.includes(yo))
        .map((aviso) => ({ ...aviso.hechos.at(-1), motivo: aviso.motivo })),
      ({ motivo }) => motivo,
    ),
  );
}

/** Una lista de enlaces a sus escenas y hechos; nada si está vacía. */
function apartado(titulo, cosas, decir) {
  if (!cosas.length) return [];
  const enlace = (cosa) => el('li', {}, el('button', { onclick: () => ir(cosa.escena, cosa.linea) }, decir(cosa)));
  return [el('h2', {}, titulo), el('ul', {}, ...cosas.map(enlace))];
}

function suPsique(momento) {
  const rasgos = psiqueEn(estado.personaje, momento);
  if (!rasgos.length)
    return el('p', { class: 'dato', style: 'margin:0' }, '¿Qué quiere? ¿Qué teme? ¿Qué no haría nunca?');
  const deTipo = (tipo) => rasgos.filter((rasgo) => rasgo.tipo === tipo);
  return el(
    'dl',
    {},
    ...Object.keys(TIPO)
      .filter((tipo) => deTipo(tipo).length)
      .flatMap((tipo) => [
        el('dt', {}, TIPO[tipo]),
        ...deTipo(tipo).map(({ texto, vencido }) =>
          el('dd', { class: vencido ? 'vencido' : '', title: vencido ? 'Superado' : '' }, texto),
        ),
      ]),
  );
}

function susVinculos(personajes, momento) {
  const yo = estado.personaje,
    filas = personajes
      .filter((otro) => otro !== yo)
      .flatMap((otro) => {
        const ida = vinculoEn(yo, otro, momento),
          vuelta = vinculoEn(otro, yo, momento);
        if (!ida && !vuelta) return [];
        return [
          el('dt', {}, otro),
          ida ? el('dd', {}, `${yo} siente: ${decirVinculo(ida)}`) : null,
          vuelta ? el('dd', {}, `${otro} siente: ${decirVinculo(vuelta)}`) : null,
        ];
      });
  return filas.length
    ? el('dl', {}, ...filas)
    : el('p', { class: 'dato', style: 'margin:0' }, 'Nadie siente nada por nadie todavía.');
}
