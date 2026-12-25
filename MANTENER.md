# Mantener Ghostwriter

Para quien vaya a cambiar el código. Cómo se usa está en [README.md](README.md); por qué es así, en
[DISEÑO.md](DISEÑO.md); el evaluador, Lean y Markov, en [MOTORES.md](MOTORES.md).

## Empezar

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m ghostwriter app .
```

Lo último abre la app con los ejemplos de esta carpeta. Al cambiar algo de `ghostwriter/web/estatico/` basta con recargar
la página; si cambias Python, vuelve a arrancarla.

Antes de dar un cambio por bueno:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

Las pruebas no necesitan Ollama ni conexión: la IA es de mentira. Las de Lean se saltan si no lo has compilado
([cómo](MOTORES.md#el-validador-formal)). Para una sola parte, `pytest -q pruebas/test_saga.py`.

## Las ideas que lo explican casi todo

1. **El `.ghost` y el manuscrito son la única verdad.** Todo lo demás (avisos, grafo, trama, línea de tiempo) se vuelve a
   deducir de esos dos archivos. `.ghostwriter/motores.sqlite` guarda las evaluaciones y lo que aprende Markov: si se borra, la
   novela sigue entera.
2. **El núcleo decide, la IA solo propone.** Si algo es una contradicción lo dice Z3, no un modelo de lenguaje. Lo que
   lee la IA entra marcado con `#?` hasta que alguien lo aprueba.
3. **El texto y los documentos del autor no salen del equipo.** Un solo módulo abre conexiones, [ollama.py](ghostwriter/ia/ollama.py), y solo con este
   equipo. Hay pruebas que fallan si otro lo intenta.
4. **Nada se guarda si deja la historia rota.** Se ensaya el cambio, se vuelve a leer todo y solo entonces se escribe.

## Las capas

El código está en `ghostwriter/`, en capas. Cada una usa solo las de más abajo en esta tabla;
[test_capas.py](pruebas/test_capas.py) lo comprueba.

| Capa | Qué hace | Empieza a leer por |
|---|---|---|
| `terminal` | Las órdenes de `python -m ghostwriter` | [principal.py](ghostwriter/terminal/principal.py) |
| `web` | El servidor de la app, y la página en `web/estatico` | [rutas.py](ghostwriter/web/rutas.py) |
| `escritor` | El modelo local que escribe, por pasos o de un tirón | [por_pasos.py](ghostwriter/escritor/por_pasos.py) |
| `arnes` | Las herramientas con las que escribe un modelo | [arnes.py](ghostwriter/arnes/arnes.py) |
| `taller` | Todo lo que se puede hacer con una carpeta de historias | [taller.py](ghostwriter/taller/taller.py) |
| `versiones` | Versiones, borradores y copias, con git por debajo | [versiones.py](ghostwriter/versiones/versiones.py) |
| `evaluador` | Junta los tres motores para juzgar una idea | [evaluador.py](ghostwriter/evaluador/evaluador.py) |
| `revision` | Estilo (sin IA), auditor y crítico | [cuaderno.py](ghostwriter/revision/cuaderno.py) |
| `ia` | Leer un texto y contestar preguntas con Ollama | [ollama.py](ghostwriter/ia/ollama.py) |
| `formal` | Pregunta al validador de Lean, que está en `lean/` | [lean.py](ghostwriter/formal/lean.py) |
| `markov` | Las cadenas: qué suele venir y cómo suena | [director.py](ghostwriter/markov/director.py) |
| `flujo` | El diagrama de escenas y los caminos posibles | [diagrama.py](ghostwriter/flujo/diagrama.py) |
| `senales` | A qué libros de una saga avisar de un cambio | [senales.py](ghostwriter/senales/senales.py) |
| `grafo` | La historia como grafo de grafos | [construccion.py](ghostwriter/grafo/construccion.py) |
| `saga` | Varios libros como uno | [union.py](ghostwriter/saga/union.py) |
| `textos` | Lo que cambia con el género del texto: sus avisos, sus rimas y cómo se publica | [avisos.py](ghostwriter/textos/avisos.py) |
| `fuentes` | Los documentos de un ensayo: leerlos, comprobar citas y datos, poner las notas al pie | [respaldo.py](ghostwriter/fuentes/respaldo.py) |
| `nucleo` | Comprueba con Z3 que todo puede ser verdad a la vez | [nucleo.py](ghostwriter/nucleo/nucleo.py) |
| `manuscrito` | Partir el texto en escenas; Word y EPUB | [partes.py](ghostwriter/manuscrito/partes.py) |
| `lenguaje` | Leer el `.ghost` y decirlo en español | [lectura.py](ghostwriter/lenguaje/lectura.py) |
| `catalogo` | Qué es cada clase de texto, qué hereda y con qué configuración se escribe | [arbol.py](ghostwriter/catalogo/arbol.py) |
| `verso` | Contar sílabas, rimar y las formas de un poema. No sabe nada de historias | [medida.py](ghostwriter/verso/medida.py) |
| `almacen` | Lo que se guarda en SQLite: evaluaciones, lo aprendido, el grafo de antes | [base.py](ghostwriter/almacen/base.py) |
| `contratos` | Los mensajes entre motores, con versión | [contratos.py](ghostwriter/contratos/contratos.py) |
| `disco` | Escribir archivos sin dejarlos a medias | [disco.py](ghostwriter/disco.py) |

Qué pasa cuando alguien añade un hecho en la app:

1. La página pide `/api/cambiar` ([cambios.js](ghostwriter/web/estatico/js/historia/cambios.js)).
2. [rutas.py](ghostwriter/web/rutas.py) dice quién lo hace: [cambios.py](ghostwriter/taller/cambios.py), con su tabla
   `ACCIONES`.
3. Se lee la historia nueva ([lectura.py](ghostwriter/lenguaje/lectura.py)). Si no se puede leer, no se guarda nada.
4. Se guarda, con una copia para «Deshacer» ([historial.py](ghostwriter/taller/historial.py)).
5. [historias.py](ghostwriter/taller/historias.py) contesta la historia ya comprobada por el núcleo.
6. La página la recibe entera y vuelve a pintar la vista.

## La página

Está en `ghostwriter/web/estatico/`: [index.html](ghostwriter/web/estatico/index.html), un `.css` por tema y JavaScript en
módulos, sin compilar ni instalar nada. Hay una carpeta por vista:

| Carpeta de `js/` | Qué hay |
|---|---|
| `base` | Lo que usan todas: crear elementos (`el`), pedir al servidor (`api`), el estado, los diálogos |
| `dibujo` | Texto y capas para los diagramas |
| `fuentes` | «Fuentes»: los documentos de un ensayo, sus notas y sus ideas |
| `historia` | Abrir, cambiar y buscar cosas en la historia abierta |
| `formularios` | Los formularios de fichas y hechos |
| `editor` | «Escribir»: el texto, la cinta, los atajos, Vim y Emacs |
| `navegar` | «Grafo», y el panel de preguntas a la IA |
| `saga` | «Libros», y los avisos entre libros |
| `evaluar` | «Evaluar»: la idea, el informe y lo que podría venir |
| `escenas`, `reglas`, `flujo`, `mapa`, `personajes`, `trama` | Una vista cada una (`mapa` es la línea de tiempo) |
| `versiones` | La ventana de versiones, borradores y copias |

También va por capas: cada carpeta usa solo las de más arriba en la tabla. [principal.js](ghostwriter/web/estatico/js/principal.js)
las conecta. Para que una carpeta avise a otra que no puede importar están los sucesos
([sucesos.js](ghostwriter/web/estatico/js/base/sucesos.js)).

Todo el estado está en [estado.js](ghostwriter/web/estatico/js/base/estado.js), con cada campo explicado. Las funciones
`pintar…` lo leen y rehacen su trozo de página: no guardan nada por su cuenta.

## Cómo se añade…

**Un hecho nuevo al lenguaje** (como `coge Clara llave`):

1. Su forma, en `SUCESOS` de [vocabulario.py](ghostwriter/lenguaje/vocabulario.py): `"rompe": "rompe PERSONAJE OBJETO"`. Con eso ya se
   lee y se comprueban sus nombres. En `NOMBRES_DEBE`, qué nombra, para avisar de erratas en el plan. Si necesita leerse
   de otra manera, va en `VERBOS` de [escena.py](ghostwriter/lenguaje/escena.py).
2. Cómo se dice en español, en `FRASES` de [frases.py](ghostwriter/lenguaje/frases.py).
3. Qué cambia en la historia, en el módulo del núcleo que toque: objetos y cuerpos en
   [estado.py](ghostwriter/nucleo/estado.py), lo que sabe cada uno en [saber.py](ghostwriter/nucleo/saber.py), lo que sabe
   quien lee en [lector.py](ghostwriter/nucleo/lector.py).
4. Su formulario, en [tablas.js](ghostwriter/web/estatico/js/formularios/tablas.js): `HECHO` y `GRUPOS`.
5. Su arista, en [construccion.py](ghostwriter/grafo/construccion.py), y cómo se dice, en
   [elementos.py](ghostwriter/grafo/elementos.py), para que salga en el Grafo.
6. Su línea en la tabla del lenguaje de [README.md](README.md): de ahí sale también la guía que lee el modelo del arnés.

**Una ficha nueva** (como `personaje`): `FICHAS` de [declaraciones.py](ghostwriter/lenguaje/declaraciones.py), y `FICHA` de
[tablas.js](ghostwriter/web/estatico/js/formularios/tablas.js).

**Una comprobación nueva**: si es algo imposible, una `Regla` para Z3; [edades.py](ghostwriter/nucleo/edades.py) es el
ejemplo más corto, y se llama desde `_reglas` de [nucleo.py](ghostwriter/nucleo/nucleo.py). Si solo falta que alguien lo
explique, `nucleo.preguntar`. Si es algo que el libro debe, `nucleo.deber`.

**Una comprobación de estilo**: una función que dé `(motivo, cita)`, y su línea en `COMPROBACIONES` de
[estilo.py](ghostwriter/revision/estilo.py).

**Algo que la app pueda pedir**: el método en la clase de `taller` que toque, y su dirección en
[rutas.py](ghostwriter/web/rutas.py).

**Un subgénero** (como la fábula dentro del relato): una `Clase` en [subgeneros.py](ghostwriter/catalogo/subgeneros.py), con sus reglas al
lado. Nada más: sale solo en la app, en la terminal y en lo que se le dice al modelo. Di solo lo que cambia respecto a su madre; lo demás lo hereda. Si sabe hacer algo que ya sabe otra, usa la misma capacidad en vez de repetir sus
reglas. Para ver cómo queda, `python -m ghostwriter genero fabula`. Una clase sin nada propio no pasa las pruebas.
Si la gente lo pide con otro nombre («un tuit», «un TFG»), ponlo en su `se_dice`: así, quien lo diga no depende de que el modelo acierte.

**Una regla de escritura** («No expliques lo que ya se ve»): en [reglas.py](ghostwriter/catalogo/reglas.py), con los momentos en los que
se le dice al modelo, y en la clase o la capacidad más general a la que le valga, en [arbol.py](ghostwriter/catalogo/arbol.py). Si el
crítico también tiene que mirarla, lleva `falta`. Si a una clase le estorba una regla que hereda, la suya la quita con `anula`. En los
textos de `escritor/` va solo cómo tiene que contestar el modelo. Un modelo pequeño se pierde con muchas: hay una prueba que
pone el tope.

**Un género** (como un ensayo), que además tiene su manera de escribirse: su `Clase` en [arbol.py](ghostwriter/catalogo/arbol.py) y, si
trae órdenes nuevas al lenguaje, `DE_CADA_CAPACIDAD` en [generos.py](ghostwriter/lenguaje/generos.py); una
carpeta en `escritor/` con su `Oficio` ([novela](ghostwriter/escritor/novela/__init__.py) es el modelo), y su línea en
[oficios.py](ghostwriter/escritor/oficios.py). Sus nombres y pestañas en la página, en
[genero.js](ghostwriter/web/estatico/js/base/genero.js) y [pantalla.js](ghostwriter/web/estatico/js/base/pantalla.js). Lo que falta
para el siguiente está en [GENEROS.md](GENEROS.md).

Antes de hacer un oficio nuevo, mira si vale el de [escritor/prosa](ghostwriter/escritor/prosa/__init__.py): escribe cualquier texto que
salga solo de lo que cuenta el autor. La carta, la noticia, el discurso y el anuncio son cuatro clases con reglas
distintas y el mismo oficio. Y si se parece a otro, tómalo y cambia solo lo suyo con `replace`:
[tesis](ghostwriter/escritor/tesis/__init__.py) son los capítulos sobre el ensayo, y nada más. Para que cada dato vaya en una sola
parte está [reparto.py](ghostwriter/escritor/prosa/reparto.py): [vídeo](ghostwriter/escritor/video/__init__.py) solo le pone un ejemplo
y dos frases. Si en ese género la IA también explica cosas suyas, mira [articulo](ghostwriter/escritor/articulo/__init__.py), que añade al plan
lo que cuenta cada parte.

**Otro modelo para escribir**: una línea en `QUE_ESCRIBEN` de [ollama.py](ghostwriter/ia/ollama.py), del mejor al peor, con lo que lee el
autor al elegirlo. Sale en la app si está instalado. Antes, escribe con él un texto de cada familia y léelos enteros, y mira si sabe juzgar: mientras escribe,
él mismo dice si una frase sale de los datos. Los dos que hay cazan 24 de 27 frases con algo inventado y no protestan de ninguna de las 24
buenas. La revisión del final la hace siempre `MODELO`, escriba quien escriba. Si lo cambias, hay que volver a medir desde qué número se le
hace caso.

En «Nueva…» sale solo, en el grupo que toca según con qué se empieza (`Genero.empieza`). Lo que se le pregunta al autor va en `EMPEZAR` de
[escritor.js](ghostwriter/web/estatico/js/escritor/escritor.js); sin eso, se le pregunta lo de su familia.

**Algo que un anuncio no puede prometer** («gratis»): una línea en `PROMESAS` de [promesas.py](ghostwriter/textos/promesas.py).

**Que el texto salga con una forma** (pasos numerados, un saludo): el `molde` de su regla, que se le repite al modelo lo último. Si el
programa puede ver si está, su `se_ve`, con su función en `SE_VE` de [lo_pedido.py](ghostwriter/textos/lo_pedido.py).

**Una comprobación de los datos de una carta o un manual**: en [los_datos.py](ghostwriter/textos/los_datos.py), sin IA; con ella, en
[auditor_de_datos.py](ghostwriter/revision/auditor_de_datos.py).

**Una comprobación de un ensayo**: en [respaldo.py](ghostwriter/fuentes/respaldo.py), si no necesita IA; si la necesita, solo puede ser un
aviso, y va en [auditor_de_fuentes.py](ghostwriter/revision/auditor_de_fuentes.py).

**Una forma de poema** (como la lira): una línea en `FORMAS` de [formas.py](ghostwriter/verso/formas.py). Sale sola en todas partes.
Si lo normal es escribir una sola estrofa, como en el haiku, lleva `una_basta=True`.

**Una medida del análisis**: en [analisis.py](ghostwriter/revision/analisis.py), y cómo se enseña, en
[analisis.js](ghostwriter/web/estatico/js/editor/analisis.js).

**Palabras que deben salir primero al rimar**: en [comunes.txt](ghostwriter/verso/palabras/comunes.txt). Después hay que volver a hacer el
diccionario con `python ghostwriter/verso/palabras/hacer.py`, que lee el de ortografía de LibreOffice. Ese diccionario tiene su propia
licencia: está en [LICENCIA.md](ghostwriter/verso/palabras/LICENCIA.md).

**Algo que el autor pueda pedirle al escritor**: un método y su línea en `ACCIONES` de
[por_pasos.py](ghostwriter/escritor/por_pasos.py), y su botón en `js/escritor/`.

**Una vista**: una carpeta en `js/` con su función `pintar…`, su línea en `VISTAS` de
[principal.js](ghostwriter/web/estatico/js/principal.js), qué enseña en `PARTES` de
[pantalla.js](ghostwriter/web/estatico/js/base/pantalla.js), y su botón y su hueco en
[index.html](ghostwriter/web/estatico/index.html). Si tiene botones fijos, exporta `preparar()` y va en `CON_BOTONES`.

**Una orden de terminal**: un módulo de `terminal` con `anadir(ordenes)`, y su nombre en
[principal.py](ghostwriter/terminal/principal.py).

**Algo que mire el evaluador**: una función en [analizadores.py](ghostwriter/evaluador/analizadores.py) que dé hallazgos, y su
sitio en la tabla de la clase de propuesta que toque. Di siempre su naturaleza: solo lo `DEMOSTRABLE` puede suspender una idea.

**Tocar el validador de Lean**: una regla va en [Reglas.lean](lean/Ghostwriter/Reglas.lean), su teorema en
[Garantias.lean](lean/Ghostwriter/Garantias.lean) y, si necesita otro dato, en
[estado.py](ghostwriter/formal/estado.py) y en el contrato. `test_formal.py` compara Lean con el núcleo en historias al azar.
Después, `lean/empaquetar.sh`: el validador que se usa es el de `lean/bin`, y una prueba avisa si no sale de este código.

Ese guion solo compila para tu equipo. Los demás los compila y los prueba GitHub cada vez que se sube un cambio de `lean/`
([validador.yml](.github/workflows/validador.yml)). Cuando acabe, mira su número con el primer mandato, ponlo en el segundo y
haz un commit con lo que llegue:

```bash
gh run list --workflow validador.yml --limit 1
gh run download NÚMERO --dir lean/bin && chmod +x lean/bin/*/ghostwriter-lean*
```

Si cambias la versión de Lean, cambia también las huellas de ese archivo por las que publica
[leanprover/lean4](https://github.com/leanprover/lean4/releases).

**La lectura de ideas**: con Ollama abierto, `python pruebas/medir_ideas.py` dice cuántos hechos acierta, inventa y olvida. Mídela
antes y después de tocar [descomponer.py](ghostwriter/evaluador/descomponer.py), [suposiciones.py](ghostwriter/evaluador/suposiciones.py)
o las preguntas al modelo.

**Las preguntas sobre las fuentes**: con Ollama abierto, `python pruebas/medir_fuentes.py` dice si el modelo distingue un hecho de una
opinión, y lo que apoya una nota de lo que no.

**Un campo en un contrato**: si es opcional, sube la segunda cifra de la versión; si rompe a quien lo lee, archivo nuevo (`v2`).

**Una herramienta del arnés**: el método en [arnes.py](ghostwriter/arnes/arnes.py) y su descripción en
[herramientas.py](ghostwriter/arnes/herramientas.py), con el mismo nombre.

## Costumbres

- El código está en español, sin tildes ni eñes en los nombres. Los textos para quien escribe, con todas.
- Un personaje cualquiera va en genérico: «habla solo», no «habla sola».
- Un módulo, un tema, y su primera línea lo dice. Si una función no cabe en la pantalla, casi siempre son dos.
- Mejor una tabla (`ACCIONES`, `VERBOS`, `FRASES`) que una cadena de `if`.
- Los comentarios dicen por qué, no qué.
- Los errores para quien escribe son `ErrorGhost`, y dicen cómo arreglarlo.
- Un fallo se arregla con una prueba que fallaba antes.
- Tiene que funcionar con Python 3.9, que es el que trae macOS.

## Publicar una versión

El número está en [\_\_init\_\_.py](ghostwriter/__init__.py); el instalador lo coge de ahí. [interfaz.py](interfaz.py) se queda en la raíz
porque lo arrancan las apps que ya están instaladas.
