# Propuesta: escribir de lo general a lo particular

Responde al requerimiento «Motor de escritura General-to-Specific». **Estado: hechas las ocho fases.** Falta publicar la
versión nueva.
Los números salen del código de antes de empezar (commit `f91d41f`) y de un prototipo desechable, hecho fuera del proyecto y probado con el
modelo local (qwen3:8b).

**En una frase:** se añade una pieza, el *catálogo*, que sabe qué es cada clase de texto y qué hereda de cuál; a partir de tu
encargo calcula una sola configuración, que puedes ver y corregir antes de escribir. Los motores que ya hay siguen separados y
reciben ese resultado.

## 1. Cómo está hoy

El camino es el mismo para todos los textos: encargo → plan → parte por parte → revisión → exportar. Lo que cambia entre
géneros está en dos sitios:

| Pieza | Qué dice | Dónde |
|---|---|---|
| `Genero` | Cómo se llaman sus partes y qué órdenes admite. De ahí salen tres capacidades: `cuenta`, `argumenta` y `versifica` | [generos.py](ghostwriter/lenguaje/generos.py) |
| `Oficio` | Cómo planea y escribe la IA: esquema del plan, instrucciones, traducción a `.ghost` | [oficio.py](ghostwriter/escritor/oficio.py) |

Son tres géneros y tres oficios, uno para cada uno, sin ninguna relación entre ellos.

**Lo que ya está bien y se reutiliza tal cual:**

- El camino por pasos y las aprobaciones ([por_pasos.py](ghostwriter/escritor/por_pasos.py)). No depende del género: hay una
  prueba que lo recorre con un género inventado.
- Las comprobaciones: núcleo, fuentes y métrica.
- El código pregunta por capacidades («¿versifica?») y no por géneros. Es la mitad de la composición que pides.
- Las 15 formas de poema. Ya son datos: añadir una es una línea.
- Los tres motores (evaluador, Lean y Markov): **ninguno sabe qué es un género**.

## 2. Problemas detectados

1. **No hay jerarquía.** Una novela de terror y una romántica reciben las mismas instrucciones. Lo único que las distingue es lo
   que escribas en la idea.
2. **Añadir un género toca demasiado.** El commit del poema modificó 69 archivos que ya existían (también traía las rimas y el
   análisis). La página elige por género en 18 sitios, casi siempre con una tabla que tiene una entrada para cada uno; un género
   nuevo que falte en una de ellas da error o enseña «undefined».
3. **Las reglas comunes están copiadas.** «No acabes con una moraleja o un resumen» está dicha en cinco sitios, cada vez con
   otras palabras: en los tres géneros y en los dos críticos. Las instrucciones de pulir la novela y el ensayo son iguales en un 70 %.
4. **Hay reglas generales que estropean géneros concretos.** Con las instrucciones de hoy, el modelo escribió tres fábulas y
   **ninguna** acabó con moraleja, porque se le prohíbe. Y aunque la pusiera, el crítico la marcaría como error.
5. **«Ensayo o informe» son dos cosas en una.** Un informe tiene que declarar una tesis y no puede llevar listas, porque el ensayo
   funciona así.
6. **Los choques no se detectan.** «Un soneto de 20 versos» sale de 14 y nadie te avisa.
7. **No se puede ver con qué reglas se escribió algo**, ni de dónde salió cada una.

## 3. Modelo conceptual

Tres ideas, y cada una hace una sola cosa:

- **Clase**: un nodo del árbol (texto › literario › poesía › soneto). Hereda de su madre, y solo de ella.
- **Capacidad**: algo que se sabe hacer y que sirve para muchas clases: narrar, dialogar, describir, explicar, analizar,
  argumentar, refutar, citar, versificar. No está en el árbol: las clases la *usan*.
- **Regla**: una instrucción suelta, con su nombre. Es **obligatoria** o **de serie** (se puede cambiar).

Tus trece dimensiones no se mezclan. Cada una tiene su sitio:

| Dimensión | Dónde vive | ¿Se comprueba sin IA? |
|---|---|---|
| Familia, género, subgénero | El árbol, sin límite de niveles | Sí |
| Tipología discursiva, recursos retóricos | Capacidades | No, salvo citar y versificar |
| Estructura, restricciones | Valores fijos y reglas obligatorias | Sí, si se pueden contar: versos, medida, rima, palabras, citas |
| Propósito, estilo, tono, voz, registro | Valores de serie, que tú cambias | No: lo mira el crítico, y es una opinión |
| Operaciones editoriales | Pulir, cambiar, acortar… Ya existen y son iguales para todos | — |

El tema no es una dimensión del género: es parte de tu encargo.

**Un detalle que tu documento no trata:** la especialización ocurre en dos sitios, en el texto entero y en cada parte. Un poemario
puede llevar un soneto y un haiku. Por eso la configuración se calcula para cada parte, partiendo de la del texto.

### El árbol

```
texto
├─ literario
│  ├─ poesía ─ soneto, haiku, verso libre, oda, elegía… (y las 15 formas que ya hay)
│  ├─ novela ─ romántica, fantástica, ciencia ficción, terror, misterio, histórica, suspense
│  └─ relato ─ cuento, microrrelato, fábula, leyenda
├─ académico
│  ├─ ensayo ─ argumentativo, expositivo, crítico, analítico, comparativo, filosófico
│  └─ tesis · monografía · artículo de investigación · revisión bibliográfica · estudio de caso
├─ profesional ─ informe, carta, manual, contrato
├─ periodístico ─ noticia, reportaje, artículo de opinión
├─ biografía ─ memorias, semblanza, diario
├─ vídeo ─ pódcast
└─ dramático ─ guion ─ corto, serie, teatro
```

La tesis no cuelga del ensayo, como pides: las dos usan la capacidad de argumentar. Las claves van en español, como el resto del
lenguaje. La novela de amor se llama `romantica` porque `romance` ya es una forma de poema.

## 4. Modelo de datos

El catálogo son tablas de Python, como las formas de hoy. No hace falta base de datos ni dependencias nuevas. Lo que ya está escrito
no se copia: el soneto del árbol toma sus versos y su rima de la forma que ya existe.

```python
Regla(clave="moraleja", dice="Acaba con la moraleja, en una frase aparte.",
      para=(PLANEAR, ESCRIBIR, CRITICAR), obliga=True, anula=("sin-moraleja",))

Clase(clave="fabula", nombre="Fábula", de="relato", dice="animales que enseñan algo",   # `dice` sirve para clasificar
      usa=(), valores={}, fija={}, reglas=(MORALEJA,))

Clase(clave="soneto", nombre="Soneto", de="poema", fija={"forma": "soneto", "versos": Entre(14, 14)})
```

La clase de los poemas se llama `poema`, y no `poesia`, porque así empiezan ya los archivos de hoy.

El resultado, la **configuración efectiva**, guarda de cada valor y de cada regla qué es, quién lo puso, si obliga y a quién tapó. No
se escribe en ningún archivo: se calcula cada vez, y así nunca se queda vieja. En el prototipo tarda 3 microsegundos.

En el `.ghost` cambian dos cosas, y los archivos de hoy siguen valiendo igual:

```
genero fabula                    # vale cualquier clase del árbol; de ella sale todo lo demás
pide tono "irónico"              # lo que quieres distinto, en todo el texto…

escena 2 "El juicio"
  pide voz "primera persona"     # …o en una sola parte
```

## 5. Herencia y composición

La configuración se calcula en un solo sitio y siempre en el mismo orden:

1. Se sube desde la clase hasta la raíz, y se aplica **de lo general a lo particular**.
2. En cada nivel entran sus capacidades, sus valores y sus reglas. Una regla que ya estaba no se repite.
3. Una regla puede *anular* otra más general: la fábula quita «sin moraleja».
4. Al final entra lo que pides tú.

Las instrucciones para el modelo **no se heredan como texto**: se eligen las reglas que tocan en ese momento (planear, escribir o
criticar) y se monta el mensaje: primero las obligatorias, después las más particulares y al final las de todos los textos. El crítico lee la misma configuración, así que no protestará de una
moraleja que se había pedido. Hay un tope de reglas por mensaje, porque un modelo pequeño se pierde con muchas: hoy es de 13, y la novela
lleva 12 al escribir.

Resultado real del prototipo para «un soneto de amor melancólico»:

| Qué | Valor | Quién lo pone | ¿Obliga? |
|---|---|---|---|
| Linaje | texto › literario › poesía › soneto | el árbol | |
| Capacidades | versificar, describir | poesía | |
| Propósito | expresar | literario | no |
| Voz | primera persona | poesía | no |
| Versos y forma | 14, soneto | soneto | **sí** |
| Tono | melancólico (tapa «neutro», de texto) | tú | no |
| Tema | amor | tú | no |

### Los motores siguen separados

El catálogo **no se mete en ningún motor**, ni los junta:

```
tu encargo ─→ catálogo ─→ configuración efectiva ─→ escritor ─→ oficio que toque
                                   │                             (prosa · con fuentes · verso)
                                   └→ comprobaciones y crítico

evaluador · validador Lean · predictor Markov:  como hoy, cada uno en su paquete y sin saber de géneros
```

- Evaluador, Lean y Markov no se tocan. Una prueba nueva impedirá que importen el catálogo.
- Los oficios también siguen aparte: el poeta mide versos y el ensayista elige citas, cada uno a su manera. Lo que cambia es que el
  oficio se elige **por capacidad**: quien usa `versificar` va al poeta, quien usa `citar` va al ensayista. Así un subgénero nuevo
  no necesita un oficio nuevo.

## 6. Conflictos

| Caso | Qué pasa |
|---|---|
| Dos valores de serie distintos | Gana el más particular. Queda apuntado |
| Lo que pides tú contra uno de serie | Ganas tú. Queda apuntado |
| Lo que pides tú contra algo obligatorio | **Se para y te lo dice**, con las salidas que hay |
| Dos reglas obligatorias que no caben juntas | Se para y te pregunta |
| Una clase quita una regla obligatoria de su madre | Error del catálogo: lo caza una prueba, no llega a ti |

Ejemplo real del prototipo, con «un soneto de 20 versos»:

> versos: pides 20 y soneto exige 14. Salidas: dejar 14 · cambiar a Verso libre · cambiar a Oda · cambiar a Elegía

**El límite:** esto detecta lo que se puede contar o elegir de una lista. Una contradicción dicha en palabras («muy formal, pero como
hablan los chavales») solo la puede sospechar el modelo, y saldrá como duda, no como error.

### Clasificar el encargo

Lo hace el modelo local en dos pasos: propone una clase de entre todas y luego baja por el árbol desde su género. Con 36 encargos:

| Manera | Aciertos | Tiempo |
|---|---|---|
| Elegir entre todas de golpe | 33 de 36 | 0,8 s |
| Los dos pasos | 36 de 36 | unos 2 s |

**Lo que salió al hacerlo** (fase 4), con encargos más parecidos a los de verdad, escritos sin mirar cómo contestaba:

| Encargos | Aciertos |
|---|---|
| 67 que no había visto, a la primera | 49 (tres de cada cuatro) |
| Los mismos, tras corregir lo que se vio en ellos | 54 |

De los 13 que quedan mal, 8 son «no me queda claro», y entonces eliges tú. Tarda unos 6 segundos. Para el tono, la voz y lo demás, el
modelo inventaba peticiones (19 de más en 22 encargos) hasta que solo se le dejó señalar palabras del autor (1 de más); con 26 encargos
nuevos recogió 17 de 24 cosas, con 2 de más. Se deja más de lo que inventa, y lo que falte se pone a mano.

Con las cartas, los manuales y los artículos (fase 5) se midió otra vez, con 129 encargos: acertó 98, otra vez tres de cada cuatro. De los
18 que no había visto, 16. Cuatro manuales los tomó por recetas, porque la receta no decía que fuera de cocina; corregida su descripción, los
acierta.

Los encargos los escribí yo, así que con los tuyos acertará menos. Además, su seguridad no sirve de guía: cuando falla se da una
probabilidad de 0,98 a 1, igual que cuando acierta. Y en la primera medida, con «Un texto sobre mi madre», que no dice qué se quiere, contestó que era un
ensayo expositivo. Por eso **nunca decide solo**: la clase sale en «Nueva…», tú la cambias, y si el encargo no basta, te lo dice.

## 7. Plan de migración

Ocho fases; las tres últimas se añadieron al acabar la quinta. Cada una acaba con todas las pruebas pasando y se puede usar sin esperar a la siguiente.

| Fase | Qué se hace | Qué notas tú |
|---|---|---|
| **1. Catálogo y configuración** (hecha) | Paquete nuevo `catalogo`, debajo de `lenguaje`. Novela, ensayo y poema pasan a ser clases, y `Genero` sale de ahí | La app, igual. En la terminal, `genero` enseña el árbol y cada clase |
| **2. Instrucciones por reglas** (hecha) | Las instrucciones de los tres géneros se montan desde sus reglas. Primero, **letra por letra iguales** a las de hoy; después se juntan las repetidas, midiendo que no empeore | Nada, o un poco mejor |
| **3. Subgéneros** (hecha) | Los de novela, relato, ensayo y poesía. `genero fabula`, `pide`, conflictos y crítico. En la página, una tarjeta «Así se va a escribir» con cada valor y su origen | Lo eliges y lo ves |
| **4. Clasificación** (hecha) | «Cuenta qué quieres» y propone la clase | No hace falta saber el nombre del género |
| **5. Prosa general** (hecha) | Un oficio de prosa sin fichas ni fuentes: carta, manual, artículo. El informe se separa del ensayo | Géneros nuevos sin motor nuevo |
| **6. Cinco tipos más** (hecha) | Noticia, discurso, anuncio, canción y tesis, sobre lo que ya hay | Los eliges en «Nueva…» |
| **7. Los que piden algo propio** (hecha) | Contrato, guion y biografía, con sus fichas y sus comprobaciones. Y el vídeo | Cuatro géneros más |
| **8. Que escriba mejor** (hecha) | Artículos y manuales con su plan, y un modelo local más grande | Eliges quién escribe |

**Lo que salió en la fase 3**, con fábulas, microrrelatos, un relato, una elegía y un cuento de terror escritos por la IA y leídos enteros:

| Qué pasaba | Qué se hizo | Antes | Ahora |
|---|---|---|---|
| La fábula se quedaba en bucle y salía cortada | Si da vueltas, se escribe otra vez sin dejar que se repita | 4 de 5 | 0 de 5 |
| La fábula no acababa con su moraleja | El programa lo ve y pide solo esa frase | 0 de 2 | 4 de 4 |
| No hacía caso a «en primera persona» | Lo que pide el autor se repite al final del encargo | 0 de 5 | 5 de 5 |

El modelo sigue siendo pequeño: pone alguna raya de diálogo donde habla el narrador, fuerza versos para que rimen y, en un relato de dos
escenas, la segunda casi repitió la primera. Lo último lo avisa la app.

En la fase 3, las tablas de la página buscan por linaje: si no hay entrada para «fábula», usan la de su madre. Lo que depende de tener
personajes pasa a depender de la capacidad de narrar, y así vale también para el relato.

**Lo que salió en la fase 5**, con cartas, un correo, una receta, un manual, dos artículos y un informe escritos por la IA y leídos enteros:

| Qué pasaba | Qué se hizo |
|---|---|
| La carta a la abuela salió firmada por «Luis», que era el nombre de un ejemplo de las instrucciones | Ningún ejemplo lleva nombres, y se comprueba quién firma |
| Ponía datos que nadie había dado: «desde el curso anterior» | Los meses, los días y «el año pasado» se comprueban como las cifras y los nombres, sin IA |
| En la receta, «4 patatas» pasaba por bueno porque el autor había dicho «para 4 personas» | Se compara la cantidad y también lo que se cuenta |
| Las instrucciones para cambiar un enchufe eran peligrosas y el programa las daba por terminadas | Los pasos que propone la IA quedan pendientes hasta que el autor diga que los ha comprobado |
| El manual repetía en cada apartado los materiales y los pasos de antes: 56 líneas de 103 | Otro molde: 22 de 89, y cada apartado cuenta desde el 1 |
| El informe se quedaba sin plan: cinco intentos repitiendo la misma idea | Repetir notas en dos secciones es una duda, y la decide el autor |

Lo que sigue flojo es del modelo: las cartas y los correos se pueden mandar con pocos retoques; los artículos dan vueltas a lo mismo, y
los manuales repiten pasos de un apartado a otro y hay que comprobarlos enteros.

**Lo que salió en la fase 6**, con once clases de texto escritas por la IA varias veces y leídas enteras:

| Qué pasaba | Qué se hizo |
|---|---|
| La noticia inventaba un alcalde y sus motivos para llegar a las palabras pedidas | El largo sale de lo que dan de sí los datos. Las frases entre comillas que no ha dado el autor se avisan |
| Con el largo justo, la crónica copiaba las notas del autor | Se le dice que son apuntes, no frases para copiar. A un discurso se le deja casi el doble de sitio |
| El homenaje contaba lo que la persona «siempre decía», y nadie lo había dicho | La propia regla hablaba de lo que decía: cambiada |
| La canción, verso a verso, tardaba ocho minutos y perdía el hilo; el estribillo no decía lo del plan | La letra se pide entera, unos veinte segundos. De varias, se queda la que menos repite |
| «A la octava no volvió» se tomaba por la octava real, y el corrido salía en estrofas medidas | Una forma cuenta si el autor habla de ella, no si la palabra coincide |
| En el corrido, los treinta que salvó el barquero acababan muertos | Los hechos del encargo no se cambian: una regla suya |

**La tesis** no se había escrito nunca entera, porque se quedaba sin plan. Se escribió cinco veces, con tres documentos cortos, y cada lectura
enseñó algo:

| Qué pasaba | Qué se hizo |
|---|---|
| El plan se rechazaba cinco veces porque una sección solo tenía una nota | Es una duda, y la decide el autor |
| «El concejal asegura que el trasvase no sirve» acababa siendo «el trasvase no sirve», con su cita | El programa le pone «Según el acta…», y avisa si el autor se lo deja |
| «Los autores consideran que ahorra en mantenimiento», y no lo dice ningún documento | Poner algo en boca de un documento sin citarlo también avisa, sin IA |
| Al corregir, el modelo borraba lo que no gustaba, y contaba como mejora: así se perdió la recomendación principal | Un arreglo que pierde una cita, o casi medio texto, se deshace |
| Una sección acababa copiando el final de la anterior | Si el modelo no lo cambia, lo quita el programa |

La última salió completa: ocho secciones en cuatro capítulos, 800 palabras, unos veinte minutos, y con cada cifra citada. Es un borrador corto,
no una tesis para entregar: da de sí lo que dan los documentos. Repite en la sección 6 lo de la 5 y dice que arreglar la red sale más barato sin
una cuenta que lo demuestre; eso último lo señala la revisión. También traía la frase inventada de «los autores consideran»: el aviso se hizo
después de leerla, y ahora la señala. En total deja unas veinte cosas por pulir.

**¿Sigue acertando el tipo de texto?** Sí, y ahora mejor, con cinco géneros más entre los que elegir:

| Encargos | Antes | Ahora |
|---|---|---|
| Los 129 de las fases 4 y 5 | 98 | 108 |
| 26 de los géneros nuevos | 19 | 25 |
| 30 que no se usaron para ajustar nada | | **27** |

Lo que más ayudó fue no preguntarle al modelo lo que el autor ya ha dicho: si empieza por «una canción de cuna…» o «mi TFG…», es eso. Los
nombres que usa la gente van en el catálogo (`se_dice`), así que un género nuevo trae los suyos. De los 25 que quedan mal, 10 son «no me
queda claro», y eliges tú. Tarda unos 7 segundos.

Al mirarlo salió otro fallo: «una receta de la abuela esconde un crimen» es una novela, y proponía una receta. De 12 principios así, acertaba 1. Con una
pregunta más («¿pide un texto, o cuenta algo que pasa?») acierta 10, y 9 de otros 10 que no había visto. A cambio, «la noticia de la inundación
del mercado» la toma por una novela.

Algunas respuestas de los encargos viejos se cambiaron antes de medir, porque su género ya existe: «mi TFG» antes solo podía contestar que aún no
sabía escribirlo.

Lo que sigue flojo: la canción casi no rima si no se pide una forma, y con forma sale peor. La noticia y los anuncios se pueden usar con
pocos retoques. En los discursos se cuelan frases hechas, y en un homenaje, algún elogio que no ha dado el autor.

**Lo que salió en la fase 7**, con once textos escritos por la IA y leídos enteros, casi todos en más de una vuelta: cuatro
contratos, una biografía, una semblanza, unas memorias, un corto, una obra de teatro, un vídeo y un pódcast:

| Qué pasaba | Qué se hizo |
|---|---|
| Con todos los datos delante, cada etapa de una biografía los contaba todos otra vez | Los datos se reparten en el plan, cada uno en su etapa, y tú los cambias de sitio. Si una cuenta lo de otra, el programa quita la frase |
| Se perdía un trozo de un dato: «…para el entierro de mi abuelo» | El programa mira cada trozo. Avisa, y se lo pide a la IA |
| El modelo cambiaba quién hace qué en un contrato: «el Vendedor paga» por «me paga» | Lo decide la gramática, no el modelo. Lo que no está decidido se deja en un hueco entre corchetes |
| «Si se echa atrás, pierde los 1.000 euros»: no decía quién | «El Comprador pierde los 1.000 euros si se echa atrás» |
| Una frase del contrato se dejaba «no tiene golpes» | No se acepta. Se le dice qué falta, y a la segunda lo pone |
| El vídeo se inventaba otra receta: aceite, 180 grados, «no hace falta levadura» | Solo explica lo que has contado. Lo demás se quita |
| En el corto se le daba la lista de lo que ya se había dicho, para que no lo repitiera, y lo copiaba: 11 de 23 réplicas | A cada escena se le cuenta lo que ya ha pasado, no lo que se dijo: 0 de 20 |
| En la obra, Lola hablaba «en off» estando delante | Quien hace algo en una escena queda apuntado como presente |

**¿Sigue acertando el tipo de texto?** Con dieciséis clases más entre las que elegir, sí:

| Encargos | Antes de la fase 7 | Ahora |
|---|---|---|
| Los 111 de las fases 4 y 5 que se han vuelto a medir | 90 | 91 |
| 26 de los géneros de la fase 6 | 25 | 24 |
| 30 que no se usaron para ajustar nada | 27 | 27 |
| 24 de los géneros nuevos, sin haberlos visto | | **20** |

Tras corregir lo que se vio en los 24, acierta 21. De los tres que quedan, dos son biografías que toma por semblanzas, que son
biografías cortas, y en el otro pregunta.

Lo que sigue flojo:

- **Los guiones.** Se entienden y no se contradicen, pero son lo que mejor enseña que el modelo es pequeño: diálogos de frases cortas que
  dan vueltas a lo mismo y, en el teatro, una indicación entre paréntesis en casi todas las réplicas. Prohibírselas quitaba el diálogo.
- **Las biografías.** Pone alguna frase de relleno («dejó una herencia material y simbólica»). Cuando el programa no puede quitarla sin perder
  un dato tuyo, la deja y avisa.
- **El pódcast.** En primera persona se inventa gustos de quien habla («me apasiona la música»), y eso la revisión no siempre lo ve.
- **Los contratos.** A veces deja un hueco para algo que ya habías dicho. Y no sabe de leyes: escribe lo que acordáis, no si es válido.

**Lo que salió en la fase 8**, con dieciocho textos escritos por la IA y leídos enteros, la mitad en más de una vuelta:

| Qué pasaba | Qué se hizo |
|---|---|
| Los tres apartados de un artículo contaban lo mismo | El plan dice qué explica cada uno y reparte tus datos, como en una biografía |
| «Mi mujer y yo llevamos el bar» acababa en tercera persona, con cosas de ti que no habías dicho | Si hablas de lo tuyo, va en primera persona, y lo que cuente de ti sin que lo hayas dicho se quita |
| Al corregir una palabra repetida, borraba la frase entera, o ponía un sinónimo falso: «magnetismo» por «atracción» | Por estilo no se quita ninguna frase, y se le dice que no cambie la palabra por otra que no sea exacta |
| El manual para purgar un radiador no apagaba la caldera, y dos apartados iban sin numerar | Lo que hay que apagar o dejar enfriar va lo primero, y si el modelo no numera los pasos, los numera el programa |
| Un soneto, verso a verso con el modelo grande: veinte minutos y sin sentido | Se le pide entero, se le devuelve con lo que le pasa a cada verso y solo se rehacen los que sigan cojeando: ocho minutos, y se entiende |
| Se tiraban versos por llevar «quiere», «dedos» o «información», que no estaban en el diccionario de rimas | Están, o se sabe de dónde salen |
| Si el modelo se quedaba en bucle, se caía toda la escritura | Cuenta como una respuesta a medias, y se vuelve a pedir |

**El modelo grande.** Gemma 4 de 12B, en un Mac de 16 GB con chip de Apple, al lado de Qwen 3 de 8B, con lo leído en esta fase y en las anteriores:

| Texto | Qwen 3 | Gemma 4 |
|---|---|---|
| Artículo para el blog de un bar | Se entiende, con relleno | 1 min. Se puede publicar |
| Contrato de alquiler | Igual | 1 min y medio. Igual: las cláusulas salen de lo que has dicho |
| Soneto | 11 min. Mide y rima, pero no dice nada | 8 min. Mide, rima y cuenta una escena |
| Biografía de una abuela | Alguna frase de relleno | 1 min y medio. Sin relleno y sin un dato inventado |
| Corto de dos escenas | Diálogos que dan vueltas a lo mismo | 14 min. Se sostiene; la segunda escena vuelve a empezar como la primera |
| Novela corta, tres escenas | Prosa plana | 12 min. Un borrador que se lee bien, con algún gesto repetido |
| Ensayo con tres documentos | Se sostiene, con frases de relleno | 20 min. Cada afirmación con su cita, y nada que no esté en los documentos |
| Manual para purgar un radiador | 3 min. Manda desconectarlo y tumbarlo | 2 min. Los pasos son los que son; repite alguno de un apartado a otro |

Juzgar, juzgan parecido: los dos cazan 24 de 27 frases con algo inventado y no protestan de ninguna de 24 buenas. Por eso, quien escribe también decide
si una frase sale de tus datos. Turnarse con el otro obligaba a cargar y descargar modelos a cada frase: el contrato tardaba nueve minutos.

Lo que sigue flojo:

- **Lo que el modelo no sabe.** En el artículo de las mareas dijo que son por «magnetismo», y en el gallinero no dice de qué tamaño tiene que ser la malla. Te lo
  señala para que lo compruebes, pero no sabe si es verdad.
- **Los poemas con medida.** Ya tienen hilo, pero los versos que se rehacen solos se notan: «el rincón valle».
- **Las historias largas.** No se ha escrito ninguna entera con el modelo grande: a doce minutos cada tres escenas, un libro son muchas horas.

**Lo que no recomiendo:** meter de golpe todos los nombres de tu catálogo. Una clase sin ninguna regla ni valor propio solo es una
etiqueta. Entrará cuando tenga algo que decir, y una prueba lo exigirá.

## 8. Pruebas

| Tu criterio | Cómo se demuestra |
|---|---|
| 1–3. Jerarquía, herencia y especialización | El soneto recibe lo de poesía y lo literario; la tesis no recibe nada del ensayo; no hay ciclos ni madres que no existan |
| 4. Capacidades que se combinan | Ensayo, tesis y artículo de opinión comparten la misma regla de argumentar |
| 5. Reglas sin duplicar | Ninguna regla con el mismo texto dos veces; ninguna instrucción fuera del catálogo |
| 6–7. Restricciones y conflictos | Soneto de 20 versos, haiku con rima, microrrelato de 2000 palabras: los tres se paran y ofrecen salidas |
| 8. Se puede inspeccionar | `ghostwriter genero fabula` la enseña en la terminal, con el origen de cada cosa, y la app en su tarjeta |
| 9. Género nuevo sin tocar el núcleo | Una prueba añade un subgénero **solo con datos** y recorre el camino entero |
| 10. Novela, ensayo y poema siguen bien | Las 958 pruebas de hoy, y las instrucciones letra por letra iguales en la fase 1 y al empezar la 2 |
| 11. Lo heredado se usa de verdad | Se mira el mensaje que recibe el modelo. Y con el modelo real: 3 de 3 fábulas con moraleja, frente a 0 de 3 hoy |
| 12. Comportamiento jerárquico | Todo lo anterior, en `pruebas/test_catalogo.py` |
| Motores separados | Evaluador, Lean y Markov no importan el catálogo |

## Riesgos

- **El modelo es pequeño.** Las reglas hacen que cumpla más (la moraleja), no que escriba mejor: las fábulas de la prueba cumplen y
  siguen siendo flojas.
- **Fase 2.** Cambiar unas instrucciones que ya funcionan puede empeorar el resultado. Por eso primero salen idénticas, y cada cambio
  posterior se mide con el modelo antes de quedarse.
- **Archivos nuevos en versiones viejas.** Un `.ghost` con `genero fabula` no se podrá abrir en versiones anteriores a esta. Al revés
  no hay problema: los de hoy se abren igual.
