/** La lista de escenas de la izquierda, con sus capítulos. Se ordenan arrastrándolas. */

import { $, decir, el, icono, plural } from '../base/dom.js';
import { estado } from '../base/estado.js';
import { conSuNombre, cuenta, porPartes, segunGenero } from '../base/genero.js';
import { pintar } from '../base/pantalla.js';
import { capituloNuevo, escenaNueva, renombrarCapitulo } from './organizar.js';
import { cambiar } from '../historia/cambios.js';
import { deEscena, escenaDe, ideasDe, poemaDe } from '../historia/datos.js';
import { ir } from '../historia/ir.js';

export function pintarEscenas() {
  const { escenas, origen } = estado.historia,
    sePuedenMover = !origen && escenas.length > 1,
    lista = cuenta() ? [botonDeEscena(null, 'Fichas', 'Personajes, secretos, hilos…')] : [];
  if (!origen && (porPartes() || !estado.historia.escenas.length)) lista.push(botonesDeNueva());
  let capitulo = null;
  for (const escena of escenas) {
    if (escena.capitulo && escena.capitulo !== capitulo) lista.push(botonDeCapitulo(escena.capitulo, sePuedenMover));
    capitulo = escena.capitulo;
    const boton = botonDeEscena(escena.id, `${escena.id}. ${escena.titulo}`, segunGenero(LO_SUYO)(escena));
    if (escena.capitulo) boton.classList.add('encap');
    if (sePuedenMover) hacerArrastrable(boton, escena);
    lista.push(boton);
  }
  if (sePuedenMover) lista.push(sitioDelFinal(escenas.at(-1)));
  $('escenas').replaceChildren(...lista);
}

/** Lo que se dice de cada una debajo de su título. */
const LO_SUYO = {
  novela: ({ lugar }) => lugar || 'Lugar sin indicar',
  ensayo: ({ id }) => plural(ideasDe(id).length, 'idea', 'ideas'),
  poema: ({ id }) => {
    const poema = poemaDe(id);
    return poema
      ? `${poema.forma?.nombre ?? 'Verso libre'}, ${plural(poema.versos.length, 'verso', 'versos')}`
      : 'Por escribir';
  },
  prosa: ({ prosa }) =>
    prosa ? plural(prosa.split(/\s+/).filter(Boolean).length, 'palabra', 'palabras') : 'Por escribir',
};

const botonesDeNueva = () =>
  el(
    'div',
    { class: 'nuevos' },
    el('button', { class: 'mas', title: conSuNombre('Nueva escena'), onclick: escenaNueva }, conSuNombre('+ Escena')),
    el('button', { class: 'mas', title: 'Nuevo capítulo', onclick: capituloNuevo }, '+ Capítulo'),
  );

function botonDeEscena(id, titulo, subtitulo) {
  const choques = estado.historia.avisos.filter(
      (aviso) => aviso.clase === 'choque' && aviso.hechos.some((hecho) => hecho.escena === id),
    ).length,
    dudas = deEscena(id).filter((hecho) => hecho.duda).length;
  return el(
    'button',
    { 'aria-current': estado.escena === id, onclick: () => ir(id) },
    titulo,
    el('small', {}, subtitulo),
    choques || dudas
      ? el(
          'small',
          {},
          choques
            ? el('b', {}, cuenta() ? plural(choques, 'choque', 'choques') : plural(choques, 'aviso', 'avisos'))
            : '',
          choques && dudas ? ', ' : '',
          dudas ? el('i', {}, `${dudas} por aprobar`) : '',
        )
      : null,
  );
}

function botonDeCapitulo(capitulo, sePuedenMover) {
  const { origen } = estado.historia;
  const boton = el(
    'button',
    {
      class: 'cap',
      title: origen
        ? 'Los capítulos salen de los títulos de tu Word'
        : conSuNombre('Renombrar el capítulo. Suelta aquí una escena para que empiece este capítulo.'),
      disabled: !!origen,
      onclick: () => renombrarCapitulo(capitulo),
    },
    capitulo,
  );
  if (sePuedenMover)
    recibirEscenas(boton, () => {
      const primera = estado.historia.escenas.find(
        (escena) => escena.capitulo === capitulo && escena.id !== estado.arrastrada,
      );
      return { antesDe: primera ? primera.id : null, capitulo };
    });
  return boton;
}

function sitioDelFinal(ultima) {
  const final = el('div', { id: 'alfinal', hidden: true }, 'Suelta aquí para poner al final');
  recibirEscenas(final, () => ({ antesDe: null, capitulo: ultima.capitulo || '' }));
  return final;
}

// Arrastrar

function hacerArrastrable(boton, escena) {
  boton.draggable = true;
  boton.prepend(icono('agarre', 'ico agarre'));
  boton.title = 'Arrastra para cambiar de sitio o de capítulo';
  boton.ondragstart = (evento) => {
    estado.arrastrada = escena.id;
    evento.dataTransfer.setData('text/plain', escena.titulo);
    evento.dataTransfer.effectAllowed = 'move';
    setTimeout(() => ($('alfinal').hidden = false));
  };
  boton.ondragend = () => {
    estado.arrastrada = null;
    $('alfinal').hidden = true;
    document.querySelectorAll('.soltar').forEach((sitio) => sitio.classList.remove('soltar'));
  };
  recibirEscenas(boton, () => ({ antesDe: escena.id, capitulo: escena.capitulo || '' }));
}

/** Deja soltar una escena en ese elemento. `destino()` dice delante de cuál va (null: al final) y en qué capítulo. */
function recibirEscenas(elemento, destino) {
  elemento.ondragover = (evento) => {
    if (!estado.arrastrada) return;
    evento.preventDefault();
    elemento.classList.add('soltar');
  };
  elemento.ondragleave = () => elemento.classList.remove('soltar');
  elemento.ondrop = async (evento) => {
    evento.preventDefault();
    elemento.classList.remove('soltar');
    if (estado.arrastrada) await mover(estado.arrastrada, destino());
  };
}

/** Mueve la escena con su texto y sus hechos. */
async function mover(id, { antesDe, capitulo }) {
  const { escenas } = estado.historia,
    escena = escenaDe(id),
    ids = escenas.map((otra) => otra.id),
    demas = ids.filter((otro) => otro !== id),
    i = antesDe ? demas.indexOf(antesDe) : demas.length,
    despuesDe = i > 0 ? demas[i - 1] : null,
    yaEstabaAhi = despuesDe === ids[ids.indexOf(id) - 1] && (escena.capitulo || '') === capitulo;
  if (antesDe === id || yaEstabaAhi) return;
  if (!(await cambiar({ accion: 'organizar', escena: id, titulo: '', despues_de: despuesDe, capitulo }))) return;
  const movida = estado.historia.escenas.find((otra) => otra.titulo === escena.titulo);
  if (movida) {
    estado.escena = movida.id;
    pintar();
  }
  decir(
    `«${escena.titulo}» está en su sitio nuevo. ${conSuNombre('Los números de las escenas han cambiado; «Deshacer» lo devuelve todo.')}`,
    true,
  );
}
