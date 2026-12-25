/** Los diálogos para crear, mover y borrar escenas y capítulos. */

import { preguntar } from '../base/dialogos.js';
import { $, el, plural } from '../base/dom.js';
import { estado, libre } from '../base/estado.js';
import { conSuNombre, segunGenero } from '../base/genero.js';
import { cambiar } from '../historia/cambios.js';
import { capitulos, escenaDe } from '../historia/datos.js';
import { ir } from '../historia/ir.js';

/** Desplegable para elegir detrás de qué escena va otra. `excepto`: la que se está moviendo. */
function elegirSitio(excepto, actual) {
  const escenas = estado.historia.escenas.filter((escena) => escena.id !== excepto),
    campo = el(
      'select',
      {},
      el('option', { value: '' }, 'Al principio'),
      ...escenas.map(({ id, titulo }) => el('option', { value: id }, `Después de ${id}. ${titulo}`)),
    );
  campo.value = actual ?? '';
  return campo;
}

/** Campo de texto que sugiere los capítulos que ya hay. */
function elegirCapitulo(actual) {
  const campo = el('input', { list: 'lcaps', placeholder: 'Sin capítulo' }),
    sugerencias = el('datalist', { id: 'lcaps' }, ...capitulos().map((capitulo) => el('option', { value: capitulo })));
  campo.value = actual || '';
  return { campo, etiqueta: el('label', {}, 'Capítulo', campo, sugerencias) };
}

const nota = (texto) => el('p', { class: 'dato', style: 'margin:0' }, texto);

// Escenas

export async function escenaNueva() {
  if (!libre()) return;
  const { escenas, manuscrito } = estado.historia,
    titulo = el('input', { placeholder: 'La confesión', required: true }),
    texto = el('textarea', { placeholder: 'Se puede dejar vacío y escribirlo después, o que lo escriba la IA' }),
    sitio = elegirSitio(null, estado.escena ?? escenas.at(-1)?.id),
    capituloVecino = () => (escenaDe(sitio.value) ?? escenas[0])?.capitulo,
    capitulo = elegirCapitulo(capituloVecino());
  sitio.addEventListener('change', () => {
    capitulo.campo.value = capituloVecino() || '';
  });
  const crear = await preguntar(
    conSuNombre('Nueva escena'),
    'Crear',
    el('label', {}, 'Título', titulo),
    ...(manuscrito ? [el('label', {}, 'Texto', texto)] : []),
    ...(escenas.length ? [el('label', {}, 'Posición', sitio)] : []),
    capitulo.etiqueta,
  );
  if (!crear) return;
  const creada = await cambiar({
    accion: 'escena',
    titulo: titulo.value,
    texto: texto.value,
    despues_de: sitio.value || null,
    capitulo: capitulo.campo.value,
  });
  if (creada) irALaPosicion(sitio.value ? posicion(sitio.value) + 1 : 0);
}

const posicion = (id) => estado.historia.escenas.findIndex((escena) => escena.id === id);

const irALaPosicion = (i) => ir(estado.historia.escenas[i].id);

/** «Organizar…»: cambiar el título, el sitio o el capítulo de la escena abierta, o borrarla. */
export async function organizar() {
  if (!libre()) return;
  const i = posicion(estado.escena),
    escena = estado.historia.escenas[i],
    titulo = el('input', { required: true }),
    sitio = elegirSitio(estado.escena, estado.historia.escenas[i - 1]?.id),
    capitulo = elegirCapitulo(escena.capitulo);
  titulo.value = escena.titulo;
  const guardar = await preguntar(
    conSuNombre('Organizar escena'),
    'Guardar',
    el('label', {}, 'Título', titulo),
    el('label', {}, 'Posición', sitio),
    capitulo.etiqueta,
    nota(conSuNombre('Al cambiar de sitio, los números de las escenas cambian y lo anotado va detrás.')),
    el(
      'button',
      { type: 'button', style: 'margin-top:12px;color:var(--rojo)', onclick: () => $('dlg').close('borrar') },
      conSuNombre('Borrar esta escena…'),
    ),
  );
  if ($('dlg').returnValue === 'borrar') return borrar(escena, i);
  if (!guardar) return;
  const despuesDe = sitio.value || null;
  const movida = await cambiar({
    accion: 'organizar',
    escena: estado.escena,
    titulo: titulo.value,
    despues_de: despuesDe,
    capitulo: capitulo.campo.value,
  });
  if (!movida) return;
  // los números de escena han cambiado: si estaba antes que la otra, al irse la otra ha bajado uno
  const otra = despuesDe ? posicion(despuesDe) : -1;
  irALaPosicion(i < otra ? otra : otra + 1);
}

const QUE_SE_QUITA = {
  novela: 'Se quitan su texto y sus hechos.',
  ensayo: 'Se quita su texto; las ideas y las notas se quedan.',
  poema: 'Se quitan sus versos.',
  prosa: 'Se quita su texto; tus datos se quedan.',
};

async function borrar(escena, i) {
  const { escenas, hechos } = estado.historia,
    detras = hechos.filter((hecho) => hecho.verbo === 'tras' && hecho.args[0] === estado.escena).length,
    seSueltan = detras
      ? ` También se quita el orden de ${plural(detras, 'escena que va', 'escenas que van')} después de ella.`
      : '';
  const seguro = await preguntar(
    `Borrar «${escena.titulo}»`,
    'Borrar',
    el('p', {}, `${segunGenero(QUE_SE_QUITA)}${seSueltan} «Deshacer» lo recupera.`),
  );
  if (!seguro) return;
  const borrada = await cambiar({ accion: 'borrar_escena', escena: estado.escena }),
    quedan = estado.historia.escenas;
  if (borrada && quedan.length < escenas.length) ir(quedan[Math.min(i, quedan.length - 1)]?.id ?? null);
}

// Capítulos

export async function renombrarCapitulo(viejo) {
  if (!libre()) return;
  const titulo = el('input', { required: true });
  titulo.value = viejo;
  const guardar = await preguntar(
    'Renombrar capítulo',
    'Guardar',
    el('label', {}, 'Título', titulo),
    nota(conSuNombre('Para llevar una escena a otro capítulo, abre esa escena y pulsa «Organizar…».')),
  );
  if (guardar && titulo.value.trim() !== viejo) cambiar({ accion: 'capitulo', viejo, nuevo: titulo.value });
}

/** Un capítulo empieza en una escena que ya está, o al final del libro con una nueva. */
export async function capituloNuevo() {
  if (!libre()) return;
  const AL_FINAL = '__fin__',
    { escenas, manuscrito } = estado.historia,
    titulo = el('input', { placeholder: 'III. La tormenta', required: true }),
    donde = el(
      'select',
      {},
      ...escenas.map((escena) => el('option', { value: escena.id }, `Empieza en ${escena.id}. ${escena.titulo}`)),
      el('option', { value: AL_FINAL }, conSuNombre('Al final, con una escena nueva')),
    ),
    tituloDeEscena = el('input', { placeholder: 'La confesión' }),
    texto = el('textarea', {}),
    camposDeEscena = [
      el('label', {}, conSuNombre('Título de la escena'), tituloDeEscena),
      ...(manuscrito ? [el('label', {}, conSuNombre('Texto de la escena'), texto)] : []),
    ],
    explicacion = nota();
  donde.value = estado.escena && escenaDe(estado.escena) ? estado.escena : AL_FINAL;
  const ajustarCampos = () => {
    const alFinal = donde.value === AL_FINAL;
    for (const campo of camposDeEscena) campo.hidden = !alFinal;
    tituloDeEscena.required = alFinal;
    texto.required = alFinal && !!manuscrito;
    explicacion.textContent = alFinal
      ? conSuNombre('El capítulo empieza con esta escena, al final.')
      : conSuNombre('Se lleva esa escena y lo que haya detrás hasta el próximo capítulo.');
  };
  donde.addEventListener('change', ajustarCampos);
  ajustarCampos();
  const crear = await preguntar(
    'Nuevo capítulo',
    'Crear',
    el('label', {}, 'Título', titulo),
    el('label', {}, 'Dónde', donde),
    ...camposDeEscena,
    explicacion,
  );
  if (!crear) return;
  if (donde.value !== AL_FINAL) return cambiar({ accion: 'nuevo_capitulo', titulo: titulo.value, desde: donde.value });
  const creada = await cambiar({
    accion: 'escena',
    titulo: tituloDeEscena.value,
    texto: texto.value,
    despues_de: escenas.at(-1)?.id ?? null,
    capitulo: titulo.value,
  });
  if (creada) irALaPosicion(estado.historia.escenas.length - 1);
}
