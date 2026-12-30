# Ghostwriter para cualquier texto

Ghostwriter nació para novelas. La idea es que sirva para cualquier texto (un ensayo, un informe, un poema, un contrato, un manual,
un guion), escrito con la IA de tu equipo y con una persona que decide en cada paso. Se añade un género cada vez, dentro
del mismo programa: no hay una app por tipo de texto, ni un editor libre sin comprobaciones.

## El mismo camino para todos

**Encargo → plan → parte por parte → revisión → exportar.**

La IA propone un plan y no escribe nada hasta que lo apruebas. Después escribe parte por parte y se para donde tú digas:
en cada una, al acabar cada grupo, o solo si tiene dudas. Lo que propone vive en un borrador; en tu texto entra lo que
apruebas, y se puede deshacer.

## Lo que cambia de un género a otro

| Género | Sus partes | Sus fichas | Lo que se comprueba | Estado |
|---|---|---|---|---|
| Novela | escenas | personajes, lugares, secretos | que no se contradiga | hecho |
| Cuento o relato | escenas | las de una novela, sin capítulos | que no se contradiga | hecho |
| Ensayo | secciones | fuentes, notas, ideas y una tesis | que cada cita y cada dato tengan su fuente | hecho |
| Tesis | secciones, en capítulos | las de un ensayo | lo mismo | hecho |
| Informe | secciones | fuentes, notas e ideas, sin tesis | lo mismo | hecho |
| Carta o correo | una sola | tus datos | que no diga nada que no hayas dado tú | hecho |
| Manual o instrucciones | apartados | tus datos | que compruebes los pasos y las medidas que pone la IA | hecho |
| Artículo | apartados | tus datos | que no salgan cifras, fechas ni nombres nuevos | hecho |
| Noticia | una sola | tus datos | que nadie diga nada que no hayas contado tú | hecho |
| Discurso | una sola | tus datos | lo mismo, y cuánto dura en voz alta | hecho |
| Anuncio | una sola | tus datos | que no prometa nada que no hayas dicho | hecho |
| Poema | poemas | su forma | que cada verso mida y rime como pide su forma | hecho |
| Canción | canciones | su forma, si la pides | lo mismo, y que el estribillo esté escrito | hecho |
| Contrato | cláusulas | quién firma, y tus datos por cláusulas | que cuadre consigo mismo y que nada se dé por acordado sin que lo digas | hecho |
| Biografía | etapas | de quién es la vida, y tus datos por etapas | que las edades y los años cuadren, y que no se invente nada | hecho |
| Guion | escenas | las de una novela, y el encabezado de cada escena | lo mismo que en una novela, y que solo hable quien está | hecho |
| Vídeo o pódcast | bloques | tus datos por bloques | que no salgan pasos, medidas ni nombres que no has dado, y cuánto dura | hecho |

En el ensayo, la IA solo puede citar documentos que le das tú: un modelo local se inventa las fuentes si le dejas. Por eso no
copia las frases, las elige por su número, y el programa pone el texto del documento.

En el poema pasa algo parecido: un modelo así no sabe contar sílabas. Propone muchos versos, el programa mide y tira, y entre
los que quedan el modelo elige. La forma la decides tú: si no dices ninguna, verso libre.

En una carta, una noticia o un anuncio no hay fuentes ni personajes: lo único cierto es lo que cuentas tú. En una carta, lo que
falte sale como un hueco, `[número de contrato]`, en vez de inventado. En un manual la IA sí propone, porque si no, no serviría de nada, y
por eso te pide que lo compruebes.

## El lenguaje de un ensayo

```
genero ensayo
historia "El agua que ya tenemos"
manuscrito "agua.md"
fuente informe "fuentes/Informe red 2023.docx" "Informe anual de la red, 2023"
nota informe-1 de informe "El 31 % del agua suministrada se perdió por fugas."
tesis "La ciudad debe reparar su red antes de pagar un trasvase"
idea fugas "La red pierde casi un tercio del agua" con informe-1
idea prudencia "Conviene empezar por lo barato" propia
objecion plazo a tesis "Renovar la red llevará décadas, y mientras tanto falta agua"

escena 1 "Cuánta agua se pierde"
  debe sostiene fugas
  debe contesta plazo
```

| Línea | Significado |
|---|---|
| `fuente NOMBRE "documento" ["cómo se cita"]` | Un documento tuyo, junto al ensayo |
| `nota NOMBRE de FUENTE "frase" [segun "quién"]` | Una frase copiada de él. Tiene que estar tal cual. Con `segun`, quién lo dice en el documento |
| `tesis "…"` | Lo que el ensayo defiende. Un informe no la lleva |
| `idea NOMBRE "…" con NOTA, NOTA` | Una idea y las notas en que se apoya. Con `propia`, la dices tú |
| `objecion NOMBRE a tesis "…" [con NOTA]` | Lo que te puede responder quien no está de acuerdo. En vez de `tesis`, el nombre de la idea a la que ataca. Un informe no la lleva |

En el texto, `[[cita informe-1]]` detrás de lo que esa nota respalda, y `[[propio]]` detrás de lo que dices tú. Al citar una
nota de una idea, la sección ya la sostiene; si es una idea propia, dilo con `:: sostiene prudencia`.

Una objeción se contesta con `:: contesta plazo` en la sección que le responde. Si ninguna lo hace, avisa.

Si la nota cuenta lo que dijo alguien («Explica que…», «El concejal asegura que…»), la frase tiene que decir de quién es: «Según el
acta…». Si no, avisa: un documento que recoge una opinión no la demuestra. La IA busca quién lo dice, lo apunta con `segun` y lo pone en la
frase: «Según el técnico municipal, don Andrés Quiroga, …». Y al revés: «los autores consideran que…», en un párrafo sin
ninguna cita, también avisa.

Una tesis es igual y va por capítulos: `capitulo "La pregunta"` delante de la primera sección de cada uno.

## El lenguaje de lo que sale de tus datos

Vale para una carta, un manual, un artículo, una noticia, un discurso, un anuncio, un vídeo, una biografía y un contrato.

```
genero reclamacion
historia "Comisión indebida"
manuscrito "comision.md"
dato "El 3 de marzo el Banco Sol me cobró 45 euros"
dato "Me llamo Ana Ruiz"

escena 1 "Comisión indebida"
```

`dato "…"` es algo cierto que el texto puede decir. Sin IA se mira que cada cifra, nombre, fecha o dirección del texto salga de ahí,
que no te dejes ninguno y que no quede ningún hueco entre corchetes. Lo que das por bueno en la app se guarda como
`dato "Comprobado: …"`, y ya no avisa.

El título de una carta es para ti: al exportarla no sale.

### Repartidos: una biografía, un contrato y un vídeo

Aquí cada dato va dentro de la parte que lo cuenta. Así no se dice dos veces. Si falta uno, o un trozo de uno
(«…para el entierro de mi abuelo»), o si una parte cuenta lo de otra, avisa.

```
genero biografia
historia "Carmen Ruiz"
manuscrito "carmen.md"
vida "Carmen Ruiz" nace 1931-04-03 muere 2009

escena 1 "El taller"
  dato "A los 14 años entró en un taller de costura"
```

```
genero alquiler
historia "El piso de la calle Luna"
manuscrito "piso.md"
firmante Arrendadora "Ana Ruiz Gómez, con DNI 12345678Z"
firmante Arrendatario "Leo Paz, con documento [número del documento del Arrendatario]"

escena 1 "La renta"
  dato "La renta es de 800 euros al mes"
```

| Línea | Significado |
|---|---|
| `vida "NOMBRE" nace FECHA muere FECHA` | De quién es la biografía. Con sus fechas se hacen las cuentas de edades y años. Las dos son opcionales |
| `firmante PAPEL "quién es"` | Uno de los que firman, y cómo se le llama en todo el contrato |

Al exportar un contrato, el programa pone delante quiénes firman, numera las cláusulas y deja al final el sitio para las firmas.

## El lenguaje de un guion

El de una [novela](README.md), con personajes, lugares, secretos y objetos, y una línea más en cada escena:

```
genero corto
historia "Sin billete"
manuscrito "billete.md"
personaje Marta
lugar "Vagón"

escena 1 "El revisor"
  encabezado "INT. VAGÓN – NOCHE"
  en "Vagón"
  presentes Marta
```

En el texto, quien habla va en mayúsculas al empezar la línea, y cómo lo dice, entre paréntesis:

```
Marta mira por la ventana.

MARTA: (sin volverse) No tengo.
```

Si habla alguien que no está en la escena, avisa; a quien se le oye de lejos se le pone `(en off)`. Sin `encabezado`, sale del lugar y
de la hora de la escena.

## El lenguaje de un poema

```
genero poema
historia "Cuaderno de invierno"
manuscrito "invierno.md"
forma mia "7a 11B 7a 7b 11B" repite

escena 1 "Las llaves"
  forma soneto
escena 2 "La nieve"
  forma mia
```

| Línea | Significado |
|---|---|
| `forma NOMBRE` | Dentro de un poema, la que tiene que cumplir. Sin ella, o con `forma libre`, va en verso libre |
| `forma NOMBRE "7a 11B 7a"` | Delante de los poemas, una forma tuya: por cada verso, sus sílabas y la letra de su rima |
| `… asonante` | Rima en asonante. Si no se dice, en consonante |
| `… repite` | La estrofa se puede repetir, cada vez con rimas nuevas |

En una forma, `-` es un verso suelto (`8- 8a 8- 8a`), y `/` separa las estrofas. Las que ya hay: soneto, décima, romance, redondilla,
cuarteta, copla, cuarteto, serventesio, tercetos, lira, octava, alejandrinos, seguidilla, haiku y blancos.

En el texto, cada verso va en su línea y una línea vacía empieza otra estrofa. `[[licencia]]` al final de un verso dice que se
salta la norma a propósito.

En una canción (`genero cancion`), el estribillo se escribe una vez debajo de su etiqueta, y donde se repite basta con ella:

```
[Estribillo]
Me quedan grandes tus botas,
pero ya sé andar con ellas.

Otra estrofa.

[Estribillo]
```

También valen `[Estrofa 2]`, `[Puente]` o `[Final]`: son para ti, no cuentan como versos y no salen al exportar.

## De lo general a lo particular

Cada clase de texto cuelga de otra y hereda lo suyo: un soneto es un poema, y un poema es literario. Lo que comparten clases que no
son parientes (narrar, citar, versificar) son *capacidades*, y cada una usa las que necesita.

```bash
.venv/bin/python -m ghostwriter genero
.venv/bin/python -m ghostwriter genero soneto --pide versos=20
```

La primera enseña el árbol. La segunda, con qué se escribe un soneto y de dónde sale cada cosa; como además pide lo que un soneto no
puede ser, dice el choque y qué se puede hacer.

En un `.ghost` vale cualquier clase del árbol que sea un texto (`literario` solo reúne a otras):

```
genero fabula
historia "La cigarra"
manuscrito "cigarra.md"
pide tono "irónico"

escena 1 "La puerta"
  pide voz "la cuenta el perro"
```

| Género | Sus tipos |
|---|---|
| Novela | `romantica`, `misterio`, `terror`, `suspense`, `fantastica`, `ciencia-ficcion`, `historica` |
| Cuento o relato | `microrrelato`, `fabula`, `leyenda` |
| Ensayo | `argumentativo`, `expositivo`, `comparativo`, `critico`, `filosofico` |
| Tesis | `fin-de-carrera`, `revision` |
| Carta o correo | `reclamacion`, `solicitud`, `correo`, `personal` |
| Manual | `receta` |
| Artículo | `opinion`, `divulgativo` |
| Noticia | `cronica`, `comunicado` |
| Discurso | `brindis`, `homenaje`, `agradecimiento` |
| Anuncio | `redes`, `web`, `empleo` |
| Poema | `oda`, `elegia` y cada forma: `soneto`, `haiku`… |
| Canción | `corrido`, `nana`, `himno` |
| Contrato | `alquiler`, `servicios`, `compraventa`, `prestamo`, `confidencialidad` |
| Biografía | `memorias`, `semblanza`, `diario` |
| Guion | `corto`, `serie`, `teatro` |
| Vídeo | `podcast` |

**`pide`** dice lo que quieres distinto. Delante de las escenas vale para todo el texto; dentro de una, solo para ella.

| Se pide | Ejemplo | ¿Se comprueba? |
|---|---|---|
| `proposito`, `estilo`, `tono`, `voz`, `registro` | `pide tono "irónico"` | No: se le dice a la IA cuando escribe y cuando critica |
| `palabras` (de cada parte), `versos` (de cada poema), `partes` | `pide palabras 300` | Sí, se cuentan |
| `forma`, en un poema | `pide forma soneto` | Sí, se mide |

Si pides algo que en esa clase es obligatorio de otra manera, como un microrrelato de 2000 palabras, la IA no empieza: la app dice qué
choca y qué puedes hacer. Lo que solo venía de serie, como la voz en tercera persona, lo cambias sin más.

En la app, todo esto está en la pestaña **Escribir con IA**, en **Así se va a escribir**.

**Si no sabes el nombre**, cuenta qué quieres en **Nueva…**, o en la terminal:

```bash
.venv/bin/python -m ghostwriter genero --para "algo triste para mi abuelo, que rime"
```

La IA elige una clase entre todas y luego baja por el árbol desde su género. De cómo lo quieres (tono, voz, registro, estilo,
propósito) solo puede señalar palabras tuyas, así que no se inventa peticiones. Lo largo y la forma se leen sin IA. Lo que todavía
no se sabe escribir, como un testamento, lo dice en vez de hacerlo pasar por otra cosa. Decides tú: es una propuesta.

**Lo que se le dice a la IA sale de ahí.** Cada clase y cada capacidad tienen sus *reglas* («No acabes con una moraleja…», «Los datos
salen solo de las pruebas»), y al planear, escribir, corregir o criticar se juntan las que tocan: primero las obligatorias, después las
más particulares y al final las que valen para todos los textos. El crítico lee las mismas, así que no protesta de algo que se había pedido.

## Cómo está hecho

- **[catalogo](ghostwriter/catalogo/__init__.py)**: el árbol está en [arbol.py](ghostwriter/catalogo/arbol.py), y quien calcula lo que
  hereda cada clase, en [configuracion.py](ghostwriter/catalogo/configuracion.py). El evaluador, Lean y Markov no lo usan.
- **[subgeneros.py](ghostwriter/catalogo/subgeneros.py)**: los subgéneros, que son solo datos. Para añadir uno basta con ponerlo ahí.
- **[peticiones.py](ghostwriter/lenguaje/peticiones.py)**: la orden `pide`. Lo que no cabe, o no se cumple en el texto, lo mira
  [lo_pedido.py](ghostwriter/textos/lo_pedido.py).
- **[como_se_escribe.py](ghostwriter/taller/como_se_escribe.py)**: la tarjeta «Así se va a escribir».
- **[clasificar.py](ghostwriter/ia/clasificar.py)**: de lo que cuenta el autor a su clase. Cómo queda eso en cada clase de texto,
  sin IA, en [encargos.py](ghostwriter/taller/encargos.py), y lo largo, en
  [cantidades.py](ghostwriter/lenguaje/cantidades.py).
- **[aun_no.py](ghostwriter/catalogo/aun_no.py)**: lo que se puede pedir y todavía no se sabe escribir. Al añadir un género, se quita
  de esa lista.
- **[reglas.py](ghostwriter/catalogo/reglas.py)**: las reglas, cada una escrita una sola vez.
  [instrucciones.py](ghostwriter/lenguaje/instrucciones.py) las pone en su hueco, `{reglas}`, con el nombre que cada género da a sus
  partes.
- **[generos.py](ghostwriter/lenguaje/generos.py)**: los géneros que ya se saben escribir. Cómo se llaman sus partes sale de su clase, y
  las órdenes del lenguaje que admiten, de sus capacidades. Una historia dice el suyo en su primera línea, `genero novela`; sin ella, es una novela.
- **[oficios.py](ghostwriter/escritor/oficios.py)**: cómo planea y redacta la IA cada género. Un subgénero usa el de la clase de la que
  cuelga. El de la novela y el del relato están en [escritor/novela](ghostwriter/escritor/novela/__init__.py).
- **[oficio.py](ghostwriter/escritor/oficio.py)**: lo que tiene que saber hacer un oficio. El del ensayo está en
  [escritor/ensayo](ghostwriter/escritor/ensayo/__init__.py).
  El de todo lo que sale de tus datos, en [escritor/prosa](ghostwriter/escritor/prosa/__init__.py). Es uno para la carta, la noticia, el
  discurso y el anuncio: lo que los distingue son sus reglas. La [biografía](ghostwriter/escritor/biografia/__init__.py), el
  [vídeo](ghostwriter/escritor/video/__init__.py) y [el artículo y el manual](ghostwriter/escritor/articulo/__init__.py) escriben igual, pero
  antes reparten los datos: eso está en [reparto.py](ghostwriter/escritor/prosa/reparto.py). El artículo y el manual, además, ponen en el
  plan qué explica cada parte (`que_cuenta`), porque ahí no todo sale de tus datos. El de la [tesis](ghostwriter/escritor/tesis/__init__.py) es el del ensayo con capítulos, y el
  de la [canción](ghostwriter/escritor/cancion/__init__.py), el del poema con un estribillo.
  El del [guion](ghostwriter/escritor/guion/__init__.py) es el de la novela sin narrador. El del
  [contrato](ghostwriter/escritor/contrato/__init__.py) es distinto: escribe frase a frase, cada una desde un dato, y si el modelo no
  acierta en tres intentos, deja lo que dijiste tú.
- **[los_datos.py](ghostwriter/textos/los_datos.py)**: los datos del autor contra el texto, sin IA. Lo que no es una cifra ni un nombre
  («desde hace varios años») lo mira la IA en [auditor_de_datos.py](ghostwriter/revision/auditor_de_datos.py), y puede equivocarse.
- **[clausulas.py](ghostwriter/textos/clausulas.py)**: si un contrato cuadra consigo mismo. [firmas.py](ghostwriter/textos/firmas.py):
  quiénes firman y dónde.
- **[repartidos.py](ghostwriter/textos/repartidos.py)**: si cada parte cuenta todo lo suyo y nada de lo de otra. Se mira por las palabras que
  comparten, sin IA: si lo dices con otras muy distintas, puede avisar de más.
- **[cronologia.py](ghostwriter/textos/cronologia.py)**: las cuentas de una biografía. Al modelo no se le deja hacerlas.
- **[guion.py](ghostwriter/textos/guion.py)**: quién habla, y el encabezado de cada escena. Cómo se escribe un diálogo de guion, en
  [dialogos.py](ghostwriter/manuscrito/dialogos.py).
- **[promesas.py](ghostwriter/textos/promesas.py)**: lo que promete un anuncio y no ha dicho el autor, sin IA.
- **[estribillo.py](ghostwriter/manuscrito/estribillo.py)**: dónde va el estribillo y cómo se repite al exportar. En la vista previa lo hace
  [estribillo.js](ghostwriter/web/estatico/js/editor/estribillo.js).
- **[fuentes](ghostwriter/fuentes/__init__.py)**: leer los documentos, comprobar las citas y los datos, y poner las notas al pie.
- **[verso](ghostwriter/verso/__init__.py)**: sílabas, rimas y formas; no sabe nada de Ghostwriter. Quien mira un poema con ello es
  [metrica.py](ghostwriter/textos/metrica.py), y quien lo escribe, [escritor/poema](ghostwriter/escritor/poema/__init__.py).
- **[avisos.py](ghostwriter/textos/avisos.py)**: lo que no cuadra en el texto de cada género, junto. Aquí se enchufa la comprobación
  de uno nuevo, y con eso ya sale en el editor, en la lista de avisos, en la terminal y en el arnés.
- **[genero.js](ghostwriter/web/estatico/js/base/genero.js)**: los nombres en la pantalla. En la página, lo que solo es de algunos
  géneros lleva `data-solo="novela ensayo"`; en el código, lo que cambia de uno a otro es una tabla que se lee con
  `segunGenero`. Si en ella no está «fábula», vale la entrada de «relato», y si tampoco, la de «novela». Qué pestañas enseña cada uno está en [pantalla.js](ghostwriter/web/estatico/js/base/pantalla.js).
- **[por_pasos.py](ghostwriter/escritor/por_pasos.py)**: las paradas y las aprobaciones, iguales para todos.
- El núcleo no sabe de géneros. Comprueba lo que se le dice: donde no hay personajes, no hay edades que revisar.

Por dentro, una parte se llama siempre «escena» y un grupo de partes, «capítulo», sean lo que sean para quien escribe.

Una regla puede llevar un `molde`: cómo tiene que quedar el texto, dicho lo último de todo. Entre las demás reglas, el modelo
escribía los pasos de un manual en un solo párrafo; con el molde al final, uno en cada línea. No pongas nombres de ejemplo: los copia.

[test_generos.py](pruebas/test_generos.py) recorre el camino entero con un género de mentira, una receta sin personajes
ni lugares. Si algo de lo común vuelve a dar por hecho que el texto es una novela, esa prueba falla.
[test_subgeneros.py](pruebas/test_subgeneros.py) lo recorre con un subgénero inventado que son solo datos.

## Lo que falta para el siguiente

- Los documentos legales que no son un contrato: estatutos, un testamento, una demanda. Cada uno tiene su forma obligada.
- Lo demás ya tiene su sitio: su `Clase`, su `Genero`, su `Oficio`, su comprobación en `avisos.py` y su entrada en las tablas de la página.
