# Mantener Ghostwriter

Para quien vaya a cambiar el código. Cómo se usa está en [README.md](README.md); por qué es así, en
[DISENO.md](DISENO.md); el evaluador, Lean y Markov, en [MOTORES.md](MOTORES.md).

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
| `sistema` | Lo que cambia entre Mac, Windows y Linux: dónde está Documentos, cómo se abre un archivo | [sistema.py](ghostwriter/sistema.py) |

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
| `ia` | «La IA de este equipo»: si está Ollama, y descargar los modelos |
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
[estilo.py](ghostwriter/revision/estilo.py). Si la frase que señala se puede quitar, y no solo decir de otra manera, sácala de `COMO_SUENA`.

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
buenas. La revisión la empieza siempre `MODELO`, escriba quien escriba. Si lo cambias, hay que volver a medir desde qué número se le hace caso.

Si es bueno juzgando, ponlo también en `SABEN`: a los de esa lista se les pregunta si algo es verdad, si una objeción hace daño y si lo que ha
marcado el crítico es un fallo de verdad. Mídelo antes, porque Qwen 3 llama falso a casi todo. Se le pregunta al final de la revisión: los dos
modelos no caben a la vez en 16 GB, y cambiar de uno a otro cuesta unos segundos.

En «Nueva…» sale solo, en el grupo que toca según con qué se empieza (`Genero.empieza`). Lo que se le pregunta al autor va en `EMPEZAR` de
[escritor.js](ghostwriter/web/estatico/js/escritor/escritor.js); sin eso, se le pregunta lo de su familia.

**Algo que un anuncio no puede prometer** («gratis»): una línea en `PROMESAS` de [promesas.py](ghostwriter/textos/promesas.py).

**Que el texto salga con una forma** (pasos numerados, un saludo): el `molde` de su regla, que se le repite al modelo lo último. Si el
programa puede ver si está, su `se_ve`, con su función en `SE_VE` de [lo_pedido.py](ghostwriter/textos/lo_pedido.py).

**Una comprobación de los datos de una carta o un manual**: en [los_datos.py](ghostwriter/textos/los_datos.py), sin IA; con ella, en
[auditor_de_datos.py](ghostwriter/revision/auditor_de_datos.py).

**El plan de un libro largo**, de más de ocho escenas, va por pasos, y cada uno solo decide lo suyo: [armazon.py](ghostwriter/escritor/novela/armazon.py), quién sale y qué
se oculta; [capitulos.py](ghostwriter/escritor/novela/capitulos.py), qué pasa en cada capítulo, que tiene su función; y [escaleta.py](ghostwriter/escritor/novela/escaleta.py), cada escena. Los
junta todos [por_pasos.py](ghostwriter/escritor/novela/por_pasos.py). El capítulo que vuelve a hacer lo de otro se pide otra vez ([repetidos.py](ghostwriter/escritor/novela/repetidos.py)), y cómo se
cierra el libro lo dice `contar_el_final`. Lo que no puede salir mal no se le pide al modelo: se le quita de lo que puede elegir. En
`pruebas/test_escaleta.py`, un modelo que contesta al azar da un plan que cuadra.

**Lo que tarda ese plan** son las escenas que hay que repetir: cada una son quince segundos. Por eso:
- Un paso que no puede pasar en su lugar se arregla en el capítulo, antes de llegar a la escena ([en_su_sitio.py](ghostwriter/escritor/novela/en_su_sitio.py)).
- Un paso que se adelanta, o que se calla lo que se tenía que saber en él, también ([a_su_tiempo.py](ghostwriter/escritor/novela/a_su_tiempo.py)).
  Y al escribir, en cada escena se le quitan a la idea del autor las frases que cuentan lo que alguno de los que están no sabe todavía
  (`la_idea`). Con la idea entera delante, de nada sirve pedirle que no lo diga.
- La escena se pide en dos veces: qué pasa, y, cuando vale, lo demás. Lo que se comprueba de ella está en `_que_falla`, de lo más barato a lo
  más caro; si ninguna vale, se queda la que menos falla. Para mirar otra cosa, añade una función a esa lista. La que más importa es
  `_no_se_sabe`: que la escena donde se responde algo lo diga con todas las letras. `_no_estaba` mira que el protagonista no cuente con lo que
  pasó sin él; a los demás no se les pregunta, porque ya vivieron parte de la historia. Y `_acaba_al_reves`, que la última haga lo decidido.
- Quién lleva cada objeto lo sabe [cosas.py](ghostwriter/escritor/novela/cosas.py). Si alguien saca del maletín la libreta que se quedó en la caseta y ha
  pasado por allí, no se le pide otra escena: se apunta que la cogió entonces. Lo que se dan sin ser de los objetos del plan se empieza a
  seguir ahí mismo (`apuntar`). Si alguien coge lo que tiene quien no está, se pide otra escena sin preguntarle al modelo
  (`la_coge_sin_estar`): le parecía bien.

**Lo que responde cada pregunta del libro** se decide con ella, antes de los capítulos (`respuesta`), y queda en el `.ghost` como `# respuesta a
culpable: …`. Solo la sabe quien escribe la escena que la responde. Y a quien sale en la idea lo describe la idea (`_dicho_de`, en `armazon.py`): el
modelo, al resumirlo, le cambiaba el oficio.

**Lo que se arregla del plan antes de los capítulos**, preguntando al modelo: quien ya ha muerto pasa a los ausentes (`_sin_los_muertos`, en
`armazon.py`); cada uno se queda con su nombre de pila, sin mote (`con_nombre_de_pila`);
el protagonista no empieza sabiendo lo que va a averiguar (`_sin_saberlo_ya`, en [repaso.py](ghostwriter/escritor/novela/repaso.py)); y las palabras que
no existen se cambian ([bien_escrito.py](ghostwriter/escritor/novela/bien_escrito.py)), porque lo que está mal ahí sale mal en todo el libro.

**Lo que se adelanta y no se arregla puliendo** se quita (`_quitar_lo_adelantado`, en [escritor.py](ghostwriter/escritor/escritor.py)): solo unas pocas frases, y si con eso
quedan menos hallazgos.

**Lo que se arregla sin volver a escribir** está en `_acabada`, de [corrector.py](ghostwriter/escritor/corrector.py): cada réplica en su párrafo,
y nadie llama «mi tío» al de otro ([parentesco.py](ghostwriter/textos/parentesco.py)). Y al pulir no entra una frase en la que un objeto pierda
su nombre (`_la_estropea`): el papel de la venta acababa siendo «el recibo» y «el título de propiedad».

**Una clase de escena nueva**: una línea en `SITUACIONES`, en [situaciones.py](ghostwriter/escritor/novela/situaciones.py), con la gente que pide. Lo que hace un
capítulo en el libro está en `EN_MEDIO`, en `capitulos.py`; lo que ocurre alrededor de una escena, en `MIENTRAS`, en `escaleta.py`.

**Que las escenas no se parezcan al leerlas**: cada una empieza y acaba de una manera (`EMPIEZA` y `ACABA`, en [textos.py](ghostwriter/escritor/novela/textos.py)), y lo que
ya ha salido en muchas lo encuentra, sin IA, [imagenes.py](ghostwriter/revision/imagenes.py): las parejas («hoja» y «mesa») en todo el libro, y
las palabras sueltas («nudillos») en las escenas de al lado. Se cuentan también las escenas que van detrás: al escribir otra vez la primera, el
resto del libro ya está. La palabra que haga falta para contar lo que pasa no se prohíbe. Al corregir se cambian cuatro imágenes cada vez
(`IMAGENES_DE_UNA_VEZ`, en [corrector.py](ghostwriter/escritor/corrector.py)), y nunca con sinónimos: a «la maleta de cuero marrón», si el lector ya sabe cómo es, se la llama «la maleta».

Lo que dos personajes llaman igual en voz alta («la galería norte») es el nombre de la cosa, no una imagen gastada, y no se toca
(`_como_se_llaman`). Prohibido, el modelo lo llamaba «el túnel del norte».

**Que pulir no estropee** lo que ya estaba bien: un cambio no entra si repite la frase de al lado o deja a las siguientes sin saber de quién hablan
([vecinas.py](ghostwriter/escritor/vecinas.py)) o si usa una palabra que
ahí no se dice y la de antes no la usaba (`_la_estropea`, en `corrector.py`): «observó el lomo del hombre».

**Un nombre que el plan no tiene** lo ve, sin IA, `sin_presentar`, en [encargo.py](ghostwriter/escritor/encargo.py): el muerto se llamaba Ricardo, y en una escena era Santiago Rivas. Si es uno
del plan al que le falta una letra o la tilde («Remedio», «Ines»), lo arregla [nombres_enteros.py](ghostwriter/escritor/nombres_enteros.py).

**Las palabras que no existen** («chiruiera»): en [ortografia.py](ghostwriter/revision/ortografia.py). Un modelo señala las raras de una lista suelta, y el que sabe
decide con la frase delante. En 103 escenas ya escritas encontró ocho de nueve y se equivocó en dos.

**Los nombres mal escritos** («Eustakio»): en [nombres_propios.py](ghostwriter/escritor/novela/nombres_propios.py), y solo los del plan de la IA. Se le pide al modelo
que los escriba como en un registro civil, y se cambia el que sale distinto. Lo mide `python -m pruebas.medir_nombres`.

**En qué año pasa el libro**, si la idea no lo dice: en [epoca.py](ghostwriter/escritor/novela/epoca.py). Lo de «en la guerra» se queda en su fecha, y la gente y las
escenas se mueven los años que hagan falta. Pedírselo al modelo no servía: con tal de seguir en 2024, la madre tenía al hijo con setenta años.
El año de cada «hace veinte años» de la idea lo pone [hace_anos.py](ghostwriter/textos/hace_anos.py).

**Que una escena no deshaga lo de otra**: en [continuidad.py](ghostwriter/revision/continuidad.py). De cada escena se apunta lo que deja hecho, y se guarda con su
revisión en el cuaderno. Se comparan de dos en dos los apuntes que comparten palabras: con todos los del libro delante, el modelo los copiaba. A quien
escribe se le recuerdan los que tocan a su escena. Añade unos quince segundos por escena.

**Lo que hizo «alguien» y nadie cuenta**: en el plan, [cabos_sueltos.py](ghostwriter/escritor/novela/cabos_sueltos.py) le pone una pregunta con su respuesta, y `repaso` elige
la escena donde se sabe. En el texto, [misterios.py](ghostwriter/revision/misterios.py) busca solo preguntas de «¿Quién…?»: con todas las que se puede hacer un lector, la
mitad eran detalles que a nadie le importan. Si el plan dice que la página la arrancó Anselmo y en una escena la arranca Inés, lo ve `auditar_quien_fue`, sin IA y
solo con lo que no se hace dos veces (`UNA_SOLA_VEZ`).

**Que los detalles no cambien**: el plan los fija con `dato` y `trasfondo`, y se le recuerdan a quien escribe en cada escena. Las fechas las
comprueba, sin IA, [lo_de_antes.py](ghostwriter/textos/lo_de_antes.py), también si alguien dice «en el sesenta»; lo demás, `auditar_detalles`, en
[auditor.py](ghostwriter/revision/auditor.py). Dónde está cada objeto, sin IA, en [objetos.py](ghostwriter/textos/objetos.py): se le dice a quien escribe, y si aun así sale lo que lleva otro o se quedó en otro sitio, avisa
`auditar_objetos`. Y si a las siete y media hay «luz del mediodía», lo ve, sin IA, [horas.py](ghostwriter/lenguaje/horas.py);
y si alguien hace algo sin estar en la escena, `auditar_ausentes`. Si es la propia escena la que lo pide, no se reescribe: lo decide el autor.

**Si una prueba apoya su frase**: `_que_no_apoyan`, en [auditor_de_fuentes.py](ghostwriter/revision/auditor_de_fuentes.py). Una cita responde de lo que tiene justo delante,
no de la frase entera. Si otra nota dice eso, o si la frase es una opinión, el hallazgo lo lleva en `en_su_lugar`, y quien escribe cambia la cita sin pedir
nada al modelo.

**Una comprobación de un ensayo**: en [respaldo.py](ghostwriter/fuentes/respaldo.py), si no necesita IA; si la necesita, solo puede ser un
aviso, y va en [auditor_de_fuentes.py](ghostwriter/revision/auditor_de_fuentes.py). Qué se mira en cada clase de texto, y en qué orden, está en
[cuaderno.py](ghostwriter/revision/cuaderno.py).

**Quién dice lo que un documento solo cuenta** («el técnico explica que…»): el nombre lo busca [testigos.py](ghostwriter/escritor/ensayo/testigos.py)
al leer las fuentes, y lo pone en el texto `_decir_quien`, en [marcas.py](ghostwriter/escritor/ensayo/marcas.py). Si no está claro qué parte de la frase es
suya, no se pone: poner en boca de alguien lo que no ha dicho es peor que callarse, y de lo que falta ya avisa `_sin_decir_quien`.

**Cómo encajan unas comillas en su frase**: en [comillas.py](ghostwriter/escritor/ensayo/comillas.py). Las palabras citadas no cambian; el verbo del acta
(«Señala que…») sale fuera y la mayúscula del principio solo se queda si abre la frase. Una frase del documento que no se entiende sola («En dos de ellas…»)
se copia con la de antes: `_con_la_de_antes`, en [subrayado.py](ghostwriter/escritor/subrayado.py).

**Que la réplica del adversario no se cambie de bando**: `lleva_la_contraria`, en [segunda_opinion.py](ghostwriter/revision/segunda_opinion.py). Se le quita antes
el «quien prefiere el trasvase dirá que…», porque el modelo se fiaba de eso. Lo mide `python -m pruebas.medir_objeciones`. Al escribir la sección que la
contesta se mira lo mismo, y que no la copie: [en_la_prosa.py](ghostwriter/escritor/adversario/en_la_prosa.py).

**Algo que un arreglo no pueda llevarse por delante**: en `_estropea`, de [escritor.py](ghostwriter/escritor/escritor.py). Para un modelo
pequeño, quitar lo señalado es la manera más fácil de que no haya nada que señalar: así perdió una escena la confesión que tenía que contar.
Lo que se cose mal al cambiar una frase (una raya, unas comillas) va en `_coser`, de [retoques.py](ghostwriter/escritor/retoques.py).

**Algo que pueda estar mal en un plan** aunque cuadre: `dudar`, en su `Oficio`. Se le pide otro al modelo una sola vez; si sigue ahí, lo decide el autor.

**Un fallo de un plan que se pueda arreglar sin pedir otro**: en `asentar`, si no hace falta preguntar nada, o en `repasar`, si hay que preguntar
una cosa suelta. Los de una novela están en [asiento.py](ghostwriter/escritor/novela/asiento.py) y [repaso.py](ghostwriter/escritor/novela/repaso.py).
Lo que el núcleo ve mal en una escena de un plan largo lo cambia `corregir`, en [correccion.py](ghostwriter/escritor/novela/correccion.py), solo
en esa: otro plan entero de veinte escenas son seis minutos. Un fallo de la trama no se tapa en `asentar`: que lo corrija quien escribe.

**Un plan de muchas partes**: `a_lo_largo`, en su `Oficio`, dice cómo se pide por pasos. Lo usan las novelas, los relatos y los guiones. Un modelo
local no sabe contar: si le pides veinte escenas de palabra, te da catorce.

**Por dónde se puede atacar un ensayo**: una línea en `POR_DONDE` de [adversario/textos.py](ghostwriter/escritor/adversario/textos.py), y cómo lo lee el autor, en
[discusion.js](ghostwriter/web/estatico/js/escritor/discusion.js). El adversario da objeciones y no cambia nada; qué se hace con ellas está en
[discusion.py](ghostwriter/escritor/discusion.py). Para que otro oficio también se discuta, `discutir` en su `Oficio`. No puede bloquear: si falla,
el texto sigue como estaba, y hay pruebas de eso.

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

**La lectura de ideas**: con Ollama abierto, `python -m pruebas.medir_ideas` dice cuántos hechos acierta, inventa y olvida. Mídela
antes y después de tocar [descomponer.py](ghostwriter/evaluador/descomponer.py), [suposiciones.py](ghostwriter/evaluador/suposiciones.py)
o las preguntas al modelo.

**Las preguntas de «sí o no» al modelo** están todas en [segunda_opinion.py](ghostwriter/revision/segunda_opinion.py), y cada una se mide con Ollama abierto:

- `python -m pruebas.medir_fuentes`: si distingue un hecho de una opinión, y lo que apoya una nota de lo que no.
- `python -m pruebas.medir_verdad`: si reconoce una afirmación falsa o un paso peligroso. Una frase se pregunta con su texto delante: suelta, a la mitad de
  las buenas las llama falsas. Y a la que no se cree se le pide qué falla (`que_falla`): muchas buenas se salvan ahí.
- `python -m pruebas.medir_criticas`: si distingue un fallo de verdad de uno que el crítico se inventa.
- `python -m pruebas.medir_planes`: si el plan de una novela contradice lo que ha contado el autor, si una escena lleva la contraria a su paso, usa lo
  que lleva otro, repite otra o no cabe en su lugar, si alguien sabe lo que no ha visto, ya ha muerto o es demasiado joven para lo que hizo, y
  si el libro acaba al revés de lo decidido.
- `python -m pruebas.medir_palabras_raras`: si nota que una frase usa una palabra que ahí no se dice.
- `python -m pruebas.medir_adelantos`: si ve lo que una escena cuenta antes de que toque, y en qué frase.
- `python -m pruebas.medir_detalles`: si ve que un detalle fijado con `dato` cambia, y que sale un objeto que lleva otro. Solo se le pregunta al que sabe: Qwen 3 ve
  un cambio en casi todo.
- `python -m pruebas.medir_objeciones`: si distingue una buena objeción de una que solo molesta, y si una conclusión cambia de lado.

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

1. Cambia el número en [\_\_init\_\_.py](ghostwriter/__init__.py) y escribe su apartado en [NOVEDADES.md](NOVEDADES.md). Pásalo a `main`.
2. Sube la etiqueta: `git tag v2.3.0 && git push origin v2.3.0`.

GitHub hace el resto ([instaladores.yml](.github/workflows/instaladores.yml)): en cada sistema pasa las pruebas, construye el instalador, lo instala y
comprueba que funciona. Solo si los cinco salen bien publica la versión, con sus novedades y los instaladores. Si uno falla no se publica nada:
arréglalo, borra la etiqueta (`git push --delete origin v2.3.0`) y vuelve a subirla.

[interfaz.py](interfaz.py) se queda en la raíz porque lo arrancan las apps que instalaron las primeras versiones.

### Los instaladores

Están en `empaquetar/`. [PyInstaller](https://pyinstaller.org) mete en una carpeta Python, Z3, el validador de Lean y la página
([ghostwriter.spec](empaquetar/ghostwriter.spec)), y un guion la convierte en lo que espera cada sistema: [mac.sh](empaquetar/mac.sh),
[linux.sh](empaquetar/linux.sh) y [windows.iss](empaquetar/windows.iss). Cada uno se construye en su sistema:

```bash
.venv/bin/pip install -r empaquetar/requisitos.txt
PYTHON="$PWD/.venv/bin/python" empaquetar/construir.sh
.venv/bin/python empaquetar/probar.py
```

- Lo que hace la app al abrirse está en [escritorio.py](ghostwriter/terminal/escritorio.py), y vale también sin instalar:
  `python -m ghostwriter escritorio`.
- Si el código necesita un archivo nuevo que no sea Python, dentro de `ghostwriter/` entra solo; fuera, apúntalo en `PARA_LEER`.
- Los nombres de los instaladores no llevan la versión: la guía los enlaza con `releases/latest/download/…`.
- No van firmados, y por eso Mac y Windows avisan la primera vez. Firmarlos pide una cuenta de pago en cada uno.
