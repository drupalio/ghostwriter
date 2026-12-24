/** Lo que se puede elegir en los formularios, y cómo se escribe cada cosa en el lenguaje .ghost. */

import { estado } from '../base/estado.js';

export const losPersonajes = () => estado.historia.personajes;
export const losLugares = () => estado.historia.lugares;
export const losObjetos = () => estado.historia.objetos;
export const losSecretos = () => Object.keys(estado.historia.secretos);
export const losHilos = () => Object.keys(estado.historia.hilos);
const lasInstituciones = () => Object.keys(estado.historia.instituciones);
export const losTemas = () => Object.keys(estado.historia.temas);
export const conQuien = () => [...losPersonajes(), ...lasInstituciones()];
export const cualquierCosa = () => [...losPersonajes(), ...losLugares(), ...losObjetos()];

// Escribir

/** Las comillas dobles cierran el texto en el lenguaje: dentro van simples. */
export const comillas = (texto) => texto.replaceAll('"', "'");

/** Un nombre: entre comillas solo si le hacen falta. */
export const entrecomillar = (nombre) => (/^[\p{L}\p{N}_-]+$/u.test(nombre) ? nombre : `"${comillas(nombre).trim()}"`);

export const porque = (motivo) => (motivo ? ` porque "${comillas(motivo)}"` : '');

// Sucesos de las reglas del mundo

export const losSucesos = () => Object.values(estado.historia.posibles);

/** El nombre corto de un suceso a partir de su frase. */
export const deSuceso = (frase) =>
  Object.keys(estado.historia.posibles).find((suceso) => estado.historia.posibles[suceso] === frase);

// Psique

export const TIPO = {
  rasgo: 'Rasgo',
  deseo: 'Deseo',
  necesidad: 'Necesidad',
  miedo: 'Miedo',
  herida: 'Herida',
  creencia: 'Creencia',
  limite: 'Límite',
};

export const tiposDePsique = () => Object.values(TIPO);

export const claveDePsique = (nombre) => Object.keys(TIPO).find((tipo) => TIPO[tipo] === nombre);

export const lasPsiques = () =>
  estado.historia.psique.map(({ quien, tipo, texto }) => `${quien}, ${TIPO[tipo].toLowerCase()}: ${texto}`);

export function escribirPsique(elegida) {
  const { quien, tipo, texto } = estado.historia.psique[lasPsiques().indexOf(elegida)];
  return `${entrecomillar(quien)} ${tipo} "${texto}"`;
}

// Vínculos

/** «3 lo adora», «2 …»: los grados de una escala, de más a menos. */
export const grados = (escala) => () =>
  [3, 2, 1, 0, -1, -2, -3].map((grado) => `${grado} ${estado.historia.escalas[escala][grado]}`);

export function escribirVinculo([de, a, afecto, confianza]) {
  const grado = (nombre, elegido) => (elegido ? ` ${nombre} ${elegido.split(' ')[0]}` : '');
  return `vinculo ${entrecomillar(de)} ${entrecomillar(a)}` + grado('afecto', afecto) + grado('confianza', confianza);
}

// Dolencias

const sufridas = () => estado.historia.hechos.filter((hecho) => hecho.verbo === 'sufre');

const decirDolencia = ({ args: [quien, dolencia] }) => `${quien}: ${dolencia}`;

export const lasDolencias = () => [...new Set(sufridas().map(decirDolencia))];

export function escribirDolencia(elegida) {
  const [quien, dolencia] = sufridas().find((hecho) => decirDolencia(hecho) === elegida).args;
  return `${entrecomillar(quien)} "${dolencia}"`;
}
