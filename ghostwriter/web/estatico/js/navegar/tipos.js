/** Las capas del grafo y los tipos de punto: cómo se llaman y de qué color se pintan. */

export const CAPAS = {
  estructura: 'Estructura',
  tiempo: 'Tiempo',
  espacio: 'Lugares',
  personajes: 'Personajes',
  objetos: 'Objetos',
  saber: 'Quién sabe qué',
  trama: 'Trama y causas',
};

export const TIPOS = {
  historia: 'historia',
  libro: 'libro',
  capitulo: 'capítulo',
  escena: 'escena',
  trasfondo: 'trasfondo',
  personaje: 'personaje',
  lugar: 'lugar',
  objeto: 'objeto',
  secreto: 'secreto',
  lector: 'lector',
  hilo: 'hilo',
  suceso: 'suceso',
  institucion: 'institución',
  tema: 'tema',
  capa: 'capa',
};

/** Los puntos que solo dicen dónde está algo: unirlos no es una relación. */
export const DE_ESTRUCTURA = new Set(['historia', 'libro', 'capitulo', 'escena', 'trasfondo', 'capa']);

const COLOR_DE_CAPA = {
  estructura: 'var(--tinta)',
  tiempo: 'var(--violeta)',
  espacio: 'var(--ambar)',
  personajes: 'var(--acento)',
  objetos: '#9a7440',
  saber: 'var(--rojo)',
  trama: '#2f7fb8',
};

const COLOR_DE_TIPO = {
  historia: 'var(--tinta)',
  libro: 'var(--tinta)',
  capitulo: 'var(--tinta)',
  escena: 'var(--violeta)',
  trasfondo: 'var(--suave)',
  personaje: 'var(--acento)',
  lugar: 'var(--ambar)',
  objeto: '#9a7440',
  secreto: 'var(--rojo)',
  lector: 'var(--rojo)',
  hilo: '#2f7fb8',
  suceso: '#9a5bb0',
  institucion: '#4f7d5c',
  tema: '#b0607a',
};

export const colorDe = ({ tipo, capa }) =>
  tipo === 'capa' ? COLOR_DE_CAPA[capa] || 'var(--acento)' : COLOR_DE_TIPO[tipo] || 'var(--suave)';
