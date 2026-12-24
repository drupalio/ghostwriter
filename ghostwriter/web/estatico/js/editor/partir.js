/** «Escena aquí» y «Capítulo aquí»: lo que sigue al cursor pasa a ser una escena nueva. */

import { preguntar } from '../base/dialogos.js';
import { decir, el } from '../base/dom.js';
import { editorSucio, estado } from '../base/estado.js';
import { conSuNombre } from '../base/genero.js';
import { area } from './area.js';
import { pintarEditor } from './editor.js';
import { guardarEditor } from './guardar.js';
import { cambiar } from '../historia/cambios.js';

export const partirEscena = () => partir(false);

export const partirCapitulo = () => partir(true);

async function partir(conCapitulo) {
  const en = area().selectionStart;
  if (estado.editor.deWord)
    return decir(conSuNombre('Este texto sale de Word: las escenas y capítulos se cambian allí.'));
  const titulo = el('input', { placeholder: 'La confesión' }),
    capitulo = el('input', { placeholder: 'III. La marea', required: true }),
    crear = await preguntar(
      conCapitulo ? 'Empezar un capítulo aquí' : conSuNombre('Empezar una escena aquí'),
      conCapitulo ? 'Crear capítulo' : conSuNombre('Crear escena'),
      conCapitulo ? el('label', {}, 'Título del capítulo', capitulo) : null,
      el('label', {}, conSuNombre('Título de la escena nueva'), titulo),
      el(
        'p',
        { class: 'dato', style: 'margin:8px 0 0' },
        conSuNombre(
          'Lo que hay desde el cursor hasta el final de esta escena pasa a la nueva, con sus anotaciones. Los hechos anotados en «Fichas y reglas» se quedan en la de antes. «Deshacer» lo devuelve.',
        ),
      ),
    );
  if (!crear) return;
  await guardarEditor();
  if (editorSucio()) return; // no se ha podido guardar
  const nombre = capitulo.value.trim(),
    hecho = await cambiar({
      accion: 'partir',
      md: estado.editor.md.texto,
      en,
      titulo: titulo.value.trim(),
      ...(conCapitulo ? { capitulo_nuevo: nombre } : {}),
    });
  if (!hecho) return;
  estado.editor = null;
  await pintarEditor();
  decir(conCapitulo ? `Capítulo «${nombre}» creado.` : conSuNombre('Escena creada.'), true);
}
