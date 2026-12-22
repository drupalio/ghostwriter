# Ghostwriter

Tú escribes la historia. El fantasma vigila que no se contradiga.

## Instalar en un Mac

1. Copia esta carpeta donde quieras guardarla (no hace falta en Aplicaciones).
2. Abre `instalar.command` con doble clic. Si el Mac dice que es de un desarrollador no identificado, haz clic derecho →
   Abrir. Usa el Python que trae macOS (si falta, te dice cómo instalarlo), prepara todo en la carpeta `.venv` y crea
   `Ghostwriter.app`.
3. Para los botones «con IA», instala [Ollama](https://ollama.com). El instalador ofrece descargar el modelo `qwen3:8b`
   (unos 5 GB). Sin Ollama todo lo demás funciona, y la app avisa de qué falta si pulsas un botón de IA.
4. Abre `Ghostwriter.app`. Puedes arrastrarla a Aplicaciones o al Dock. Tus historias se guardan en
   Documentos/Ghostwriter (la primera vez trae el ejemplo «Las horas de Valdemora», y macOS pide permiso para usar Documentos).

La app abre la página en tu navegador. El programa se cierra solo unos cinco minutos después de cerrar la página,
salvo que la IA esté leyendo. Si algo falla, el detalle está en `~/Library/Logs/Ghostwriter.log`. Si mueves la carpeta,
vuelve a abrir `instalar.command`.

## Ejemplo completo

`valdemora.md` y `valdemora.ghost` («Las horas de Valdemora») son una novela corta de 24 escenas en 10 capítulos que
usa todas las opciones: cada orden del lenguaje, los siete tipos de psique, soliloquios y apartes, hilos (uno abierto
para un segundo libro), objetos que cambian de manos o se rompen, secretos, lo que sabe el lector, reglas del mundo
encadenadas (la helada y la nieve juntas dejan sin luz al pueblo), fechas sin año, un salto atrás a 2004, un sueño,
notas para ti, cursivas y diálogos con raya. Ábrelo para ver qué enseña cada vista.

Todos los hechos de las escenas están anotados dentro del texto (`valdemora.md`), con `[[hecho]]` pegado a la frase
que lo prueba y `:: hecho` para toda la escena. En `valdemora.ghost` está la teoría del mundo: personajes, lugares,
secretos, hilos, objetos, reglas, psique y vínculos.

Tiene tres fallos puestos a propósito, comentados en el texto, para que veas los avisos:

- Clara está en la estación de Valdemora a las 9:00 y en su estudio de Madrid a las 10:00, con dos horas y media de
  viaje.
- Lo que Clara siente por Mateo pasa de 0 a 3 sin explicación.
- Clara usa una lupa que no había salido antes en el libro.

## Cómo se usa

Arriba tienes seis pestañas: **Escribir · Escenas · Personajes · Línea de tiempo · Trama · Reglas**. Puedes trabajar
escribiendo, con clics, o mezclando las dos cosas: todo acaba en los mismos archivos y el núcleo lo comprueba igual.

### Escribir

Tu texto. Escribes, y entre corchetes anotas lo que es cierto en él. El núcleo lo comprueba mientras escribes, sin
IA, como Lean con una demostración. Se guarda solo al dejar de escribir.

**Sin escribir el lenguaje:** el panel de la derecha tiene botones para la escena donde está el cursor:
«Cuándo…», «Dónde…», «Quién está…» y «Otro hecho…» (muere, descubre un secreto, una emoción, un objeto, un hilo…),
y «Nueva ficha…» para personajes, lugares, secretos, viajes, psique o vínculos. Rellenas el formulario y la
anotación se escribe sola en su sitio. Si antes seleccionas una frase, el hecho queda pegado a ella.

```markdown
**1.** Clara llegó a la estación de Valdemora[[en Estación]]. Tenía treinta y seis años[[edad Clara 36]].
:: presentes Clara, Inés
```

- `[[…]]` va pegado a una frase, y esa frase es su prueba. Al escribir `[[` se cierra solo.
- Una línea que empieza por `::` vale para toda la escena.
- El lector no ve las anotaciones: desaparecen al exportar a Word.

**Lo básico son diez palabras.** Al empezar una anotación, la barra de abajo te las enseña y Tab completa la palabra
y los nombres:

| En el texto, para cada escena | En «Fichas y reglas», una vez |
|---|---|
| `cuando 2025-12-03 18:00` · cuándo pasa | `personaje Clara nace 1989-04-03` |
| `en Estación` · dónde pasa | `lugar Estación en Valdemora` |
| `presentes Clara, Inés` · quién está | `viaje Valdemora Madrid 2h30m` · lo mínimo que se tarda |
| `edad Clara 36` · la edad que dice el texto | `secreto venta "Inés vendió la maquinaria"` |
| `muere Julia` · `descubre Clara venta` | |

Con eso ya avisa de lo que más falla: alguien en dos sitios a la vez, una edad que no cuadra, un muerto que vuelve o
alguien que sabe algo antes de enterarse. El resto del lenguaje (hilos, objetos, psique, reglas del mundo…) está
abajo, por si lo necesitas.

**El panel de la derecha** habla solo de donde está el cursor: el aviso de esa línea, si lo hay, y cómo está la
escena (cuándo, dónde, quién está, qué lleva y qué sabe cada uno). «Toda la historia» tiene, plegados, todos los
avisos y lo que el libro aún debe. Si una escena no dice quién está, te propone a los personajes que salen nombrados
en ella, con un botón para añadirlos; nombrar a alguien no siempre es que esté, así que decides tú.

**Pulir la escena:** debajo, en el panel, lo que se puede mejorar en la prosa de esa escena. Sin IA, al momento:
frases hechas, muletillas, palabras repetidas muy cerca, frases todas del mismo largo o que empiezan igual. Con el
botón «Revisar con IA» (un minuto por escena, con el texto guardado) se añaden dos lectores: uno comprueba que lo
anotado lo cuente de verdad el texto, y otro marca lo que suena a máquina (decir en vez de mostrar, finales que
resumen, relleno). Pulsar un hallazgo selecciona la frase; si es una decisión tuya, «Descartar…» pide el porqué y no
vuelve a salir. Si reescribes la escena, la revisión con IA hay que repetirla.

**Guardar:** se guarda solo al dejar de escribir y al cambiar de pestaña (también con Cmd+S). Deshacer recuerda los
cambios aunque cierres el programa. Si el archivo cambió por otro lado mientras escribías, no lo pisa.

### Las vistas gráficas

- **Escenas:** cada escena con su texto y sus hechos en lista, para revisar, aprobar lo que propone la IA y añadir
  hechos con formularios. También organiza escenas y capítulos.
- **Personajes:** el grafo de vínculos y la ficha de cada uno (psique, vínculos, relaciones, edades, secretos, dónde
  aparece), en el momento de la historia que elijas. Todo se añade con botones.
- **Línea de tiempo** («¿Cuándo y dónde pasa cada cosa?»): arriba, lo que no cuadra en frases (alguien en dos sitios,
  un viaje imposible, una fecha o una edad). Debajo, el calendario con cada escena en su día y una tabla con dónde está
  cada personaje en cada escena, como en el libro o por fecha.
- **Trama** («¿Qué promete tu historia y qué sabe quien lee?»): arriba, lo que queda suelto. Debajo, una tarjeta por
  pregunta de la historia (dónde se plantea, avanza y se responde), por secreto (cuándo se entera el lector y por quién)
  y por objeto (por qué manos pasa). «Ver como tabla» lo enseña en una rejilla de escenas.
- **Reglas** («¿Cómo funciona tu mundo?»): arriba, lo que ocurre sin causa o choca con una regla. Eliges un momento del
  libro y ves el grafo (qué provoca qué, qué ha pasado y qué debería pasar), tus reglas escritas en frases y, a la
  derecha, qué viene ahora. Pulsa una caja para ver qué pasaría si ocurriera en ese momento.

Desde cualquiera de ellas, un enlace a una escena te lleva a ella en Escribir. **Más ▾** tiene la lectura con IA y
exportar a Word.

### La cinta de opciones

Encima del texto, todas las opciones del editor están en una cinta con pestañas, como en Word. A la derecha eliges
qué editas (**Texto** o **Fichas y reglas**) y guardas. Doble clic en una pestaña, o la flecha ⌃, oculta la cinta.

| Pestaña | Grupos |
|---|---|
| **Inicio** | Prosa (Cursiva, Diálogo, Nota, Soliloquio) · Estructura (Escena aquí, Capítulo aquí) · Anotar (Cuándo, Dónde, Quién, Muere, Descubre, Más…) · Buscar (Buscar, Reemplazar) |
| **Insertar** | Novela (Escena aquí, Capítulo aquí, Nota) · Prosa (Raya) · Contenido (Imagen, Texto de archivo) |
| **Anotar** | La escena (Cuándo, Dónde, Quién está) · Personajes (Edad, Muere, Descubre, Soliloquio) · Más (Otro hecho, Nueva ficha) |
| **Vista** | Ver (Vista previa, Modo zen) · Opciones (Modo noche, Sincronizar scroll, Guardar solo, Contar palabras, Contar caracteres, Ajustes…) · Ayuda (Atajos) |
| **Archivo** | Guardar · Exportar como (PDF, Word, Markdown, HTML, HTML con estilo), sin anotaciones ni notas |

Qué hace cada cosa:

- **Cursiva** (Cmd+I): énfasis, pensamientos, títulos de obras. **Diálogo / Raya** (Alt+-): al empezar la línea abre el
  diálogo y convierte un guion en raya; dentro, abre o cierra el inciso. **Nota** (Cmd+/): para ti; el lector no la ve
  y no sale al exportar. **Soliloquio:** un personaje habla para sí o dice un aparte; lo que revela lo
  sabe el lector, pero ningún otro personaje.
- **Escena aquí:** lo que sigue al cursor pasa a ser una escena nueva, con sus anotaciones. **Capítulo aquí:** además
  empieza ahí un capítulo, que se lleva las escenas que seguían en el de antes. Todo se renumera; «Deshacer» lo devuelve.
- **Anotar:** cada botón abre su formulario; lo que anotas se pega a la frase seleccionada o, sin selección, a la escena
  del cursor. Si el cursor no está en una escena, los botones se apagan y la cinta dice por qué.
- **Imagen:** desde tu equipo o una dirección web; se guarda en la carpeta `imagenes`. También puedes soltarla sobre el
  texto o pegarla. **Texto de archivo:** mete un `.md` o `.txt` en el cursor (o suéltalo sobre el texto).
- **Buscar** (Cmd+F) y **Reemplazar** (Cmd+Alt+F), con todas las coincidencias resaltadas.
- **Vista previa:** el texto como lo leerá el lector, al lado. **Modo zen** (Cmd+Shift+F, Esc para salir).
- **Ajustes…:** además de los interruptores de la cinta, el tamaño del tabulador (2, 4 u 8) y los atajos Normal, Vim o
  Emacs. Todo se recuerda en este equipo.
- **Atajos** (o la tecla ?): Cmd+S guardar, Cmd+Z / Cmd+Shift+Z deshacer y rehacer, Cmd+X sin selección corta la línea,
  Cmd+D la duplica, Tab completa un nombre.
- Abajo, las palabras y los caracteres del texto que lee el lector, y el modo de atajos.

Ghostwriter no guarda en GitHub, Dropbox ni otros servicios: tus historias son archivos en tu carpeta. Vim y Emacs
cubren lo básico.

### Arrastrar y soltar

Lo que tiene el icono ⠿ o forma de ficha se puede arrastrar:

- **Fichas al texto (Escribir):** a la derecha están tus personajes, lugares y objetos. Suelta uno sobre una frase y
  queda anotado en esa escena: un personaje, que está; un lugar, que la escena pasa ahí; un objeto, que se ve. Va al
  final de la frase, pegado a ella. Cmd+Z lo quita.
- **Escenas (Escenas):** arrastra una escena de la lista delante de otra, sobre el nombre de un capítulo para que lo
  empiece, o al final. Se mueve con su texto y sus hechos, y todo se renumera.
- **Calendario (Línea de tiempo):** cada escena está en su día. Arrástrala a otro día para cambiarle la fecha (conserva
  la hora). Las escenas que dependen de ella se mueven con ella, y si alguien ya no llega a tiempo, se marca en rojo.
- **Grafo (Personajes):** arrastra un personaje sobre otro para anotar lo que siente por él o su relación. Si lo
  sueltas en un hueco, se queda ahí; «Recolocar» vuelve a ordenarlos.

«Deshacer» devuelve cualquier cambio hecho arrastrando.

En una historia que sigue un Word, el texto es de solo lectura (se escribe en Word) y las anotaciones van en
«Fichas y reglas».

## Detalle de las vistas

```bash
.venv/bin/python interfaz.py
```

Abre http://localhost:8420. Muestra las historias `.ghost` y los manuscritos `.md` de la carpeta (o de la que
indiques: `interfaz.py mi_novela`). Solo responde a tu equipo. Los cambios se guardan al momento, y «Deshacer»
recuerda los últimos 200 de cada historia aunque cierres el programa (están en la carpeta `.ghostwriter`).

Para arrancar desde la terminal en lugar de con `Ghostwriter.app`, usa el comando de arriba.

- **Escenas:** revisa y aprueba lo que propone la IA, edita el texto de una escena sin anotaciones, indica
  cuándo ocurre y organiza escenas y capítulos.
- **Línea de tiempo:** quién está en cada escena y dónde.
- **Personajes:** vínculos, psique y arco de cada uno, en el momento de la historia que elijas.
- **Trama:** hilos abiertos y cerrados, lo que sabe el lector y dónde está cada objeto.
- **Reglas:** el grafo de cómo funciona tu mundo. Pulsa un suceso para ver qué pasaría si ocurriera en ese momento.
  El ejemplo «Las horas de Valdemora» tiene unas cuantas.
- **¿Qué podría pasar?** (en cada escena, o en Reglas) sugiere dos o tres consecuencias a corto, medio y largo plazo.
  La IA solo lee hasta esa escena, y cada idea nace de una frase tuya. Trae los hechos que supondría.
  «Llevar a una escena» te deja elegir cuáles y los ensaya antes de guardar: avisa si contradicen lo que ya hay escrito,
  si dejan algo pendiente o si cierran un hilo. El ensayo supone que las escenas sin fecha siguen el orden del libro.
- **Si escribes en Word:** guarda tu `.docx` en la carpeta de tus historias y elígelo en «Nueva historia → Seguir un
  Word». Sigues escribiendo en Word; cada vez que vuelves a Ghostwriter, lee los cambios. Las escenas se emparejan por su
  texto, así que insertar, mover o retocar capítulos no descoloca los hechos: cada uno sigue a su escena. Te dice qué
  escenas son nuevas, cuáles han cambiado y cuáles has quitado (sus hechos se van con ellas), y las citas que ya no
  están salen en Avisos. Los capítulos salen de los títulos con estilo (Título 1…), de los párrafos cortos en negrita o
  más grandes o de líneas como «Capítulo 4»; dentro de un capítulo, un separador como `* * *` empieza otra escena. El texto y el orden de las escenas se
  cambian en Word («Abrir en Word»); en Ghostwriter, solo los hechos. Lo que tachas con control de cambios no cuenta.
- **Nueva historia** crea un `.md` para el texto y un `.ghost` para los hechos. Puede partir de un libro en `.txt` o `.md`:
  lo copia y lo divide por capítulos (Capítulo IV, Chapter Four, IV…), cada capítulo en escenas por sus separadores
  (`* * *`), y las muy largas en varias partes.
- **Capítulos:** agrupan escenas en la lista de la izquierda, en el texto (`## título`) y al exportar a Word. Las
  comprobaciones son siempre por escena, porque una escena pasa en un sitio y un momento; un capítulo puede saltar de
  uno a otro. **+ Capítulo** (en Escenas, bajo «Fichas») lo empieza en una escena, y se lleva las que la siguen
  hasta el próximo capítulo, o al final del libro con una escena nueva. Pulsa el nombre de un capítulo para renombrarlo.
- **Organizar** mueve, renombra o borra una escena, o la cambia de capítulo. Se renumeran las demás y sus hechos las siguen.
  Una escena nueva entra en el capítulo de la de antes.
- **Exportar a Word** crea un `.docx` con el texto. `*cursiva*` y `**negrita**` se convierten.
- **Buscar relaciones con IA** solo propone las que una frase nombra de forma explícita, así que se deja algunas.
- **Buscar emociones con IA** propone una por personaje y escena. La psique no: la decides tú.
- **Buscar hilos, objetos y muertes con IA** (en Trama) los propone, con heridas y color de ojos y pelo, para que los apruebes.
  Rechazar un hilo o un objeto quita también lo propuesto que dependía de él. No propone reglas ni sucesos.

## Uso en la terminal

```bash
.venv/bin/python ghostwriter.py revisar valdemora.ghost
.venv/bin/python ghostwriter.py estado valdemora.ghost 9
.venv/bin/python -m pytest -q
```

Para las pruebas: `.venv/bin/pip install pytest`. Funciona con Python 3.9 o más nuevo.

## El arnés: escribir con un modelo

Ghostwriter también sirve de arnés para que una IA escriba una novela, como Lean sirve a los modelos que demuestran
teoremas: el modelo propone y el núcleo comprueba. El modelo declara el mundo y el plan del libro, con lo que debe
contar cada escena (`debe`); para cada escena pide el estado (quién está dónde, qué sabe cada uno, qué sabe el lector),
la escribe con sus anotaciones y el núcleo le contesta qué choca, qué queda sin explicar y qué le falta del plan. Lo
que no se puede leer no se guarda.

[arnes.py](arnes.py) lo ofrece como servidor MCP o desde la terminal, en JSON. Las instrucciones para el modelo, con un
ejemplo, están en [ARNES.md](ARNES.md). Los proyectos son un `.ghost` y un `.md` normales: se abren en la app, y su
«Deshacer» deshace lo que haya escrito el modelo.

```bash
claude mcp add ghostwriter -- "$PWD/.venv/bin/python" "$PWD/arnes.py" ~/Documents/Ghostwriter mcp
```

El núcleo garantiza que la historia no se contradiga. Para la prosa hay tres revisiones más, que el modelo tiene que
cerrar antes de que el libro cuente como terminado:

- **Estilo, sin IA**, en cada `escribir`: palabras repetidas muy cerca, frases hechas (las que repiten los modelos de
  lenguaje, como «un escalofrío le recorrió»), muletillas que vuelven en el libro, frases todas del mismo largo, tres
  frases seguidas que empiezan igual, adverbios en -mente, verbos de habla rebuscados, el «como ya sabes» en un
  diálogo, y fórmulas que vuelven en tres escenas o más.
- **El auditor**, con un modelo local distinto del que escribe: si la escena cuenta lo que dicen sus anotaciones (si
  anota `muere Andrés` y Andrés solo se marcha, lo dice) y si cuenta algo que nadie anotó, como un personaje que ya
  sabe un secreto.
- **El crítico**, con el mismo modelo local: lo que un editor marcaría en rojo (decir en vez de mostrar, explicar de
  más, diálogo artificial, imágenes gastadas, finales que resumen, relleno).

Cada hallazgo lleva una cita literal de la escena; si la cita no está en el texto, se tira. El auditor y el crítico
piden además una segunda opinión al modelo, con sus probabilidades, y se callan si no está claro. Un hallazgo se cierra
reescribiendo la escena o con «descartar» y un motivo, que queda escrito. En la app, lo mismo está en el Editor, en
«Pulir la escena». El modelo que revisa se cambia con la variable `GHOSTWRITER_REVISOR` (por defecto, el de la IA).

Esto ayuda, pero no garantiza un libro bueno: el crítico local acierta en lo evidente y a veces marca cosas que
funcionan. Por eso se puede descartar.

## Extraer hechos con IA (en local)

Necesita [Ollama](https://ollama.com) abierto con el modelo `qwen3:8b`. El manuscrito no sale del equipo.

```bash
.venv/bin/python extraer.py proponer valdemora.md --base valdemora.ghost
.venv/bin/python extraer.py aprobar valdemora.propuesta.ghost
.venv/bin/python ghostwriter.py revisar valdemora.propuesta.ghost
```

- `--base` toma de un `.ghost` tus personajes, lugares, viajes y secretos. Sin esa opción los deduce la IA, con peor resultado.
- Cada hecho propuesto acaba en `#?` hasta que lo apruebas.
- Se descarta todo hecho cuya cita no aparezca literalmente en la escena.
- Las escenas se separan con `**1.**`, con `***` o con un título `##`, que además empieza un capítulo.
- La IA no propone `tras`, `dura`, `viaje` ni fechas de nacimiento: eso lo añades tú.

De la trama, el código busca los nombres repetidos y las frases de muertes o heridas, y la IA solo las juzga. Por eso no ve:

- objetos que salen en una sola escena;
- una muerte o una herida contada con rodeos;
- quién suelta el objeto en un cambio de manos, a veces.

El color de ojos y pelo solo lo propone si el personaje está nombrado cerca y dos preguntas a la IA coinciden. En tres
clásicos en español, 12 de 14 propuestas eran correctas; ese doble filtro se eligió con los mismos textos.

Los hilos: la IA propone hasta cuatro por escena (planes y misterios) y luego juzga cada uno por separado. Fuera los
detalles y lo que la propia escena responde. Después recorre el libro entero buscando dónde se responde cada uno, y se
quedan los que tienen respuesta más uno de cada tres de los demás. Tarda cerca de medio minuto por escena.

En trozos del *Quijote*, *Jekyll* y *La isla del tesoro* no usados para ajustarlo propuso 23 hilos, y unos 18 me parecieron
razonables. Fallos que verás: da por cerrado un misterio cuando solo ha avanzado, y se le escapan los que el autor
insinúa sin nombrarlos (en el arranque de *Crimen y castigo*, el crimen que se prepara).

En las sugerencias, el porcentaje es lo previsible que resulta cada opción frente a las otras de su plazo. No se le
pregunta a la IA: se lee la probabilidad que da a cada respuesta, rotando el orden y suavizándola. No adivina tu historia:
en una prueba con relatos cuyo final se conocía, lo que pasaba de verdad fue la opción con más peso solo 3 veces de 31.

## Probado con clásicos

Lo probé con errores reales de novelas de dominio público, anotados a mano con su cita. El motor los caza:

| Libro | Qué no cuadra |
|---|---|
| Jekyll y Hyde | Una carta fechada el 10 de diciembre que se recibe el 9 de enero, después de una cena del día 8 |
| Guerra y paz | Vera pasa de 17 a 24 años entre 1805 y 1809 |
| Madame Bovary | Los ojos de Emma, negros y luego azules |
| Orgullo y prejuicio | Un lunes 18 de noviembre y un lunes 2 de agosto que no caben en el mismo curso |
| Don Quijote | La mujer de Sancho se llama Juana, Mari y Teresa; nadie cuenta cómo robaron el rucio |
| Moby-Dick | El Pequod se gobierna con una caña y luego con una rueda |

En *Cumbres borrascosas* y en 140 entradas fechadas de *Drácula* no acusa de nada. Estos casos los elegí yo sabiendo dónde
estaban los errores: miden el motor, no si la IA los encontraría sola.

## Lenguaje `.ghost`

Antes de las escenas:

| Línea | Significado |
|---|---|
| `historia "título"` · `manuscrito "valdemora.md"` | Título y texto donde se buscan las citas |
| `personaje Marta [nace 1992-05-02]` | La fecha puede ser año, mes o día |
| `lugar Café [en Madrid]` | Un lugar puede estar dentro de otro |
| `viaje Madrid Lima 12h` | Duración mínima, en ambos sentidos |
| `secreto hermanos "descripción"` | Algo que se puede saber o ignorar |
| `sabe Luis hermanos [desde 2010-06]` | Lo sabe desde el principio, o desde esa fecha |
| `dato Marta "color de los ojos" "negros"` | Algo que no cambia solo, de un personaje, lugar u objeto |
| `relacion Marta "hermana de" Luis` | Relación; dentro de una escena, vale desde ella |

Entre escenas, `capitulo "título"` empieza un capítulo: las escenas que lo siguen son suyas hasta el siguiente.
Solo agrupa; las escenas anteriores al primero no tienen capítulo.

Lo que pasó fuera de las páginas va en un `trasfondo`: lleva fecha y hechos como una escena, pero no tiene texto ni
cuenta para el lector. Cuenta para todo lo demás (quién tiene qué, quién sabe qué, quién está vivo):

```
trasfondo venta "Ramón vende el albarelo"
  cuando 1982-03-14
  presentes Ramón
  deja Ramón albarelo porque "lo vende para pagar el casino"
```

En un trasfondo no van `debe`, hilos, `lector`, `presenta`, `soliloquio`, `aparte` ni `menciona`: son cosas del libro.

Dentro de `escena ID "título"`:

| Línea | Significado |
|---|---|
| `cuando 2026-05-01 [18:00]` · `dura 1h` | Fecha e inicio; duración |
| `cuando 11-18` · `dia lunes` | Una fecha sin decir el año; el día de la semana |
| `dato Marta "color de los ojos" "negros"` | Lo que dice el texto aquí |
| `cambia Marta "color de los ojos" "azules" [porque "lentillas"]` | Desde aquí es otra cosa |
| `tras 5 [al menos 2h] [como mucho 1d]` | Orden respecto a otra escena |
| `en Café` · `presentes Marta, Luis` | Lugar y personajes |
| `edad Marta 34` | Edad que afirma el texto |
| `descubre Marta hermanos` | Se entera por primera vez |
| `menciona Marta hermanos` | Demuestra que ya lo sabe |
| `revela Marta hermanos a Inés` | Lo sabe y se lo cuenta a otro |
| `soliloquio Marta [hermanos]` | Habla para sí; lo que revela lo sabe el lector, nadie más |
| `aparte Marta [hermanos]` | Lo dice delante de otros sin que lo oigan; lo sabe el lector, nadie más |
| `intencional lugar "es un sueño"` | Acepta un choque (`tiempo`, `edad`, `lugar`, `conocimiento`, `vida`, `dato`) |
| `pendiente "texto"` | Hueco de trama por resolver |
| `debe muere Luis` | El plan: lo que la escena tiene que contar. No es cierto hasta que el texto lo anote; mientras, queda pendiente |

Cualquier hecho admite una cita al final: `edad Marta 34 | "Sopló treinta y cuatro velas"`.
`#` inicia un comentario.

Lo que pasa por dentro. `psique` y `vinculo` valen desde el principio si van en las fichas, o desde una escena si van en ella:

| Línea | Significado |
|---|---|
| `psique Marta miedo "el mar"` | `rasgo`, `deseo`, `necesidad`, `miedo`, `herida`, `creencia` o `limite` |
| `vinculo Marta Luis afecto 2 confianza -1` | Lo que Marta siente por Luis, de -3 a 3. No implica lo contrario |
| `emocion Marta "rabia" 4` | Lo que siente en la escena, de 1 a 5 |
| `supera Marta miedo "el mar"` | Deja de condicionarla desde aquí |
| `contradice Marta miedo "el mar" porque "su hijo se ahoga"` | Actúa contra su psique |

La trama. Los hilos, objetos y secretos se declaran en las fichas; el resto va dentro de una escena:

| Línea | Significado |
|---|---|
| `hilo carta "¿Quién envió la carta?"` | Una promesa o pregunta al lector (en las fichas) |
| `abre carta` · `avanza carta` · `cierra carta` | Dónde se plantea, se retoma y se resuelve |
| `objeto llave [de Luis]` u `objeto llave [en Piso]` | Un objeto que importa (en las fichas) |
| `muestra llave` · `destruye llave` | Se ve; deja de existir |
| `coge Marta llave` · `usa Marta llave` | Quién lo tiene |
| `da Marta llave a Luis` · `deja Luis llave [en Piso]` | Cambia de manos o de sitio |
| `lector sabe soborno` | El lector se entera por el narrador |
| `lector pista soborno` · `lector necesita soborno` | Recibe una pista; lo necesita para entender la escena |
| `lector ignora soborno` | Un personaje lo cuenta o lo descubre, pero al lector no se le dice |
| `presenta Inés` | El lector sabe quién es desde aquí |
| `sufre Luis "brazo roto"` · `sana Luis "brazo roto"` | Algo que le dura |
| `muere Luis` | No puede estar en una escena posterior |

Tipos y propiedades. Lo que puede valer algo lo declaras tú, y el núcleo rechaza lo demás («verd» no es un `Color`;
sugiere «verde»):

| Línea | Significado |
|---|---|
| `tipo Color := negro \| castaño \| verde` | Los valores posibles (con mayúscula). También hay `Personaje`, `Lugar`, `Objeto` y `Número` |
| `propiedad ojos : Personaje → Color` | No cambia sin motivo: dos valores distintos chocan si no hay un `cambia` entre medias |
| `estado herida : Personaje → Número` | Cambia cuando la historia lo dice |
| `personaje Elena nace 1991 ojos castaño` | El valor en la ficha |
| `ojos Elena verde` · `herida Elena 2` | El valor desde una escena (o en las fichas) |
| `cambia ojos Elena verde porque "lentillas"` | Una propiedad que cambia, con su motivo |

Las reglas del mundo. Los sucesos y las reglas van en las fichas:

| Línea | Significado |
|---|---|
| `suceso magia "alguien usa magia"` | Algo que puede pasar |
| `regla magia causa olvido ["siempre se cobra"]` | Si pasa lo primero, pasa lo segundo |
| `regla magia y luna causa olvido` | Hacen falta las dos cosas |
| `regla olvido puede ruptura` | Puede pasar: se predice, pero no avisa si no ocurre |
| `regla amuleto impide olvido` | No puede pasar mientras lo primero siga valiendo |
| `ocurre magia [Marta]` | Pasa en esta escena |
| `evita olvido [Marta] porque "lleva el amuleto"` | No llega a pasar, o deja de valer |

Las leyes son reglas para todos a la vez: el núcleo las prueba con cada personaje (u objeto, lugar o secreto), escena a
escena, en el orden de la cronología:

| Línea | Significado |
|---|---|
| `ley filtro : ∀ p, usa p filtro → olvida p antes de 1d "borra la memoria"` | Si pasa lo primero, lo segundo tiene que pasar en ese plazo |
| `ley amuleto : ∀ p, tiene p amuleto → ¬ olvida p` | Mientras valga lo primero, lo segundo no puede pasar |
| `ley venenos : ∀ p, usa p llave → sabe p encargo` | Si lo segundo es un estado y no hay plazo, tiene que valer ya en esa escena |
| `ley luto : ∀ p q, muere p ∧ … → ¬ … durante 7d` | Prohibido durante un tiempo |
| `ley corte : ∀ p, rango p = plebeyo ∧ presente p → ¬ tiene p corona` | Con propiedades: `=`, `≠`, `<`, `>`, `≤`, `≥` |
| `ley menores : ∀ p, edad p < 18 → ¬ usa p filtro` | La edad sale de la fecha de nacimiento |

Lo que se puede preguntar: tus sucesos (`olvida p`), `muere`, `coge`, `usa`, `da`, `deja`, `destruye`, `muestra`,
`descubre`, `revela`, `sufre`, `sana`, `presenta` (pasan en la escena) y `presente`, `en p Lugar`, `tiene`, `sabe`,
`vivo`, `muerto`, `edad` y tus propiedades (valen en la escena). Se escribe igual con palabras: `para todo p,`, `y`,
`no`, `entonces`, `->`. Una ley que no se cumple avisa como «sin explicar», con la escena; lo que debe pasar y aún no
ha pasado queda pendiente. Como en el resto del núcleo, quien no consta que se enterara de un secreto no lo sabe.
`intencional ley "motivo"` en la escena acepta el choque.

A un hilo o a un secreto se le puede añadir `abierto "sigue en el segundo libro"` para que no avise.
A `coge`, `usa`, `da`, `deja`, `muestra`, `vinculo` y `contradice`, `porque "motivo"`.

## Cómo decide

- Los hilos y el lector siguen el orden del libro. Los objetos, las heridas y las muertes, la cronología.
- Un muerto en una escena posterior es una contradicción. Lo demás de la trama son preguntas.
- El lector se entera de un secreto cuando alguien lo `descubre`, lo `revela` o lo dice en un `soliloquio` o un
  `aparte`, salvo `lector ignora`. Un soliloquio o un aparte no se lo cuenta a ningún personaje: si después otro lo
  sabe sin que nadie se lo haya contado, avisa («Inés solo lo dijo para sí en la escena 6, y nadie lo oyó»).
  También avisa de un soliloquio con gente delante (es un aparte), de un aparte sin nadie (es un soliloquio) y de
  quien habla sin estar entre los presentes. El ejemplo tiene soliloquios de Inés (escena 6) y de Tomás (escena 16), y
  apartes de Vidal (escena 9) y de Inés (escena 22).
- Usar un objeto que no había salido antes en el libro avisa: parece caído del cielo.
- Las presentaciones solo se revisan si usas `presenta` al menos una vez.
- Una herida sin curar no avisa; el Médium la recuerda en cada escena.

- Las reglas siguen la cronología. Si algo debía pasar y no pasa en todo el libro, queda como pendiente.
- Avisa si pasa algo que una regla impide, o si no ha pasado nada de lo que lo provoca. Un `porque` lo explica.
- Las predicciones salen solo de tus reglas: son consecuencias lógicas, no probabilidades.

- Avisa si alguien actúa contra su psique sin `porque` y sin haberlo superado antes.
- Avisa si un afecto o una confianza cambian 3 puntos o más de golpe sin `porque`.
- Estos avisos son «sin explicar», nunca contradicciones: la gente cambia. «Antes» es en la cronología, no en el libro.

- `madre de`, `padre de`, `hijo de` e `hija de` se comprueban con las edades (10 años de diferencia como mínimo).
  Las demás relaciones solo se muestran.
- Solo acusa cuando **ninguna** cronología posible encaja con los hechos.
- Lo que falta por contar sale como «sin explicar», no como contradicción.
- Dos valores distintos de un mismo `dato` chocan si ningún `cambia` va de uno a otro. Compara palabras: «negros» y
  «oscuros» chocan. Usa siempre la misma.
- Una fecha sin año encaja si hay algún año que cuadre con todo lo demás, día de la semana incluido.
- Un viaje no declarado solo impide estar en dos sitios a la vez.
- Solo ve los hechos escritos en el `.ghost`; la IA puede dejarse alguno.

## Licencia

MIT. Ver [LICENSE](LICENSE).
