# Ghostwriter

Tú escribes la historia. El fantasma vigila que no se contradiga.

Vale para una novela, un cuento, una fábula o un microrrelato. También para un [ensayo, una tesis o un
informe](#ensayos-tesis-e-informes), donde vigila que cada cita y cada dato salgan de tus documentos; para lo que
[escribe con lo que le cuentas](#cartas-manuales-noticias-discursos-y-anuncios) (una carta, un manual, una noticia, un discurso, un
anuncio), donde vigila que no se invente nada tuyo; para un [contrato, una biografía, un vídeo o un
guion](#contratos-biografías-vídeos-y-guiones), cada uno con sus comprobaciones; y para un [poema o una canción](#poemas-y-canciones), donde cuenta las sílabas
y te busca rimas.

## Instalar

**1. Descarga el tuyo** de la [última versión](https://github.com/drupalio/ghostwriter/releases/latest):

| Tu equipo | Archivo | Cómo se instala |
|---|---|---|
| Mac con chip de Apple (M1 o posterior) | [Ghostwriter-mac-apple.dmg](https://github.com/drupalio/ghostwriter/releases/latest/download/Ghostwriter-mac-apple.dmg) | Ábrelo y arrastra Ghostwriter a Aplicaciones |
| Mac con chip de Intel | [Ghostwriter-mac-intel.dmg](https://github.com/drupalio/ghostwriter/releases/latest/download/Ghostwriter-mac-intel.dmg) | Igual |
| Windows 10 u 11 | [Ghostwriter-windows.exe](https://github.com/drupalio/ghostwriter/releases/latest/download/Ghostwriter-windows.exe) | Ábrelo y sigue los pasos. No pide permisos de administrador |
| Ubuntu, Debian o Mint | [Ghostwriter-linux-amd64.deb](https://github.com/drupalio/ghostwriter/releases/latest/download/Ghostwriter-linux-amd64.deb) | Ábrelo con la tienda de programas, o `sudo apt install ./Ghostwriter-linux-amd64.deb` |
| Otro Linux | [Ghostwriter-linux-amd64.tar.gz](https://github.com/drupalio/ghostwriter/releases/latest/download/Ghostwriter-linux-amd64.tar.gz) | Descomprímelo y abre `ghostwriter` |

En un Mac hace falta macOS 13 o posterior. Para un Linux con chip ARM están los que acaban en `arm64`.

**2. La primera vez, tu sistema avisa** de que no conoce la app. Es porque no lleva una firma de pago, no porque haya encontrado nada:

- **Mac:** dice que «Apple no pudo verificar» la app. En esa ventana no está el botón para abrirla:
  1. Pulsa **Listo**, no lo de mover la app a la papelera o al basurero.
  2. Ve a **Configuración del Sistema** (en España, **Ajustes del Sistema**) **→ Privacidad y seguridad** y baja hasta **Seguridad**.
  3. Donde dice que se bloqueó Ghostwriter, pulsa **Abrir de todos modos** (en España, **Abrir igualmente**), y confírmalo con tu contraseña.

  Si no ves ese botón, intenta abrir Ghostwriter otra vez y vuelve ahí: solo sale un rato después de intentarlo. La primera vez, la app tarda unos
  segundos en abrirse.
- **Windows:** en «Windows protegió su PC», pulsa **Más información → Ejecutar de todas formas**.

**3. Ábrelo.** Ghostwriter sale en tu navegador, pero está en tu equipo: no hay ninguna web detrás. Tus textos se guardan en Documentos/Ghostwriter
(la primera vez trae el ejemplo «Las horas de Valdemora», y macOS pide permiso para usar Documentos).

**4. Para la IA, abre Más ▾ → La IA de este equipo…** Dice qué falta y descarga los modelos, con su avance:

- **Ollama**, el programa que la hace funcionar. Es gratis y se instala desde [su página](https://ollama.com).
- **Qwen 3** (5,2 GB): lee, revisa y propone. Hace falta siempre.
- **Gemma 4** (7,2 GB): [escribe mejor](#con-qué-modelo-escribe). Pide 16 GB de memoria.

Esa ventana también se abre sola si pides algo a la IA y le falta alguna pieza. Sin Ollama, todo lo demás funciona.

**5. Elige dónde copiar tus textos** fuera del equipo: **Más ▾ → Copia de seguridad…** ([Versiones y copias](#versiones-y-copias)). Hasta entonces,
arriba sale «⚠ Sin copia».

Las versiones y las copias usan git. En un Mac, Ghostwriter te ofrece instalarlo; en Windows se baja de [git-scm.com](https://git-scm.com). El `.deb` lo
instala solo.

El programa se cierra solo unos cinco minutos después de cerrar la página, salvo que la IA esté leyendo. Para actualizar, instala la versión nueva
encima: tus textos no se tocan. Si algo falla, el detalle está en `Ghostwriter.log`: en un Mac, en `~/Library/Logs`; en Windows, en
`%LOCALAPPDATA%\Ghostwriter`; en Linux, en `~/.local/state/ghostwriter`.

### Desde el código

Si quieres cambiar algo, o prefieres no usar los instaladores, descarga el código. En un Mac, abre `instalar.command` (si no te deja, son los
mismos pasos de arriba): prepara todo en la carpeta `.venv`, crea `Ghostwriter.app` y ofrece descargar los modelos. Si mueves la carpeta, vuelve a
abrirlo. En cualquier sistema, con Python 3.9 o posterior:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python -m ghostwriter escritorio
```

Qué ha cambiado en cada versión: [NOVEDADES.md](NOVEDADES.md).

## Ejemplo completo

`valdemora.md` y `valdemora.ghost` («Las horas de Valdemora») son una novela corta de 24 escenas en 10 capítulos que
usa todas las opciones: cada orden del lenguaje, los siete tipos de psique, soliloquios y apartes, una mentira,
un desconocido que resulta ser otro personaje, hilos (uno abierto para un segundo libro), objetos que cambian de manos o se rompen, secretos, lo que sabe el lector, reglas del mundo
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

Arriba tienes diez pestañas: **Escribir · Escribir con IA · Escenas · Personajes · Línea de tiempo · Flujo · Trama · Reglas · Evaluar ·
Grafo**.
Puedes trabajar escribiendo, con clics, o mezclando las dos cosas: todo acaba en los mismos archivos y el núcleo lo
comprueba igual.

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
- El lector no ve las anotaciones: desaparecen al exportar a Word o EPUB.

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
frases hechas, muletillas, palabras repetidas muy cerca, demasiados gestos (ojos, manos, mandíbulas), frases todas del
mismo largo o que empiezan igual. Con el botón «Revisar con IA» (un minuto por escena, con el texto guardado) se
añaden dos lectores: uno comprueba que lo anotado lo cuente de verdad el texto y que ningún secreto se cuente antes de
tiempo, y otro marca lo que suena a máquina (decir en vez de mostrar, finales que resumen, relleno). Con Gemma 4 avisa
también de lo que no sigue de una escena a otra (la llave que Nicanor ya había dado y vuelve a tener), de la pregunta
que la escena tenía que contestar y no contesta, y del misterio que nada en el libro resuelve. Pulsar un hallazgo
selecciona la frase; si es una decisión tuya, «Descartar…» pide el porqué y no vuelve a salir. Si reescribes la
escena, la revisión con IA hay que repetirla.

**Guardar:** se guarda solo al dejar de escribir y al cambiar de pestaña (también con Cmd+S). El botón dice
«Guardado ✓» cuando no queda nada por guardar. Deshacer recuerda los cambios aunque cierres el programa. Si el archivo
cambió por otro lado mientras escribías, no lo pisa. Para volver a cómo estaba la historia días atrás, o para tener una
copia fuera del equipo, mira [Versiones y copias](#versiones-y-copias).

### Escribir con IA

Tú cuentas la idea, la IA de tu equipo escribe y tú decides en cada paso. Empieza con **Nueva…** y la casilla «Escribirla con
la IA», o en la pestaña **Escribir con IA**. Hace falta [Ollama](#extraer-hechos-con-ia-en-local), y nada sale de tu equipo.

¿No sabes cómo se llama lo que quieres escribir? En **Nueva…**, cuéntalo con tus palabras («algo triste para mi abuelo, que
rime») y pulsa **Proponer qué es**. La IA propone el tipo de texto y recoge el tono, la voz o el largo que hayas pedido. Lo
cambias o lo quitas ahí mismo, y si no le queda claro, te lo dice. Se equivoca más o menos en una de cada cuatro.

1. **La idea.** Dos o tres frases, cuántas escenas y de qué largo.
   En **Así se va a escribir** ves de qué tipo es (una fábula, una novela de terror…), le pides otro tono u otra voz y lees las
   reglas que sigue la IA, cada una con su origen. Si pides algo que no cabe, te lo dice antes de empezar.
2. **El plan.** Quién sale, qué se oculta y qué pasa en cada escena, ya comprobado por el núcleo. También lo que pasó antes, con su
   fecha, y lo que no cambia en todo el libro: míralo, porque la IA se inventa lo que no le has dicho y ya no lo suelta. Corrígelo ahí
   mismo, pide un cambio con tus palabras («que no muera nadie») o pide otro. Al aprobarlo, sus fichas y escenas pasan a tu historia.
3. **Cada escena.** La lees y la corriges ahí mismo, pides un cambio («más corta», «con más diálogo») u otra versión, y la
   apruebas. **La de antes** recupera la versión anterior. Debajo del texto ves si choca con algo, si sale alguien que no estaba
   en el plan y qué conviene mirar.

En **Se para** eliges cuánto la vigilas: en cada escena, al acabar cada capítulo, o solo si tiene dudas (algo se contradice, el
texto no cuenta lo que pide el plan, sale alguien de más, copia otra escena o queda mucho por pulir). Con esta última, lo demás entra solo, y algo
se le escapará: el modelo no ve todos sus errores. Para un texto que te importe, mejor escena a escena.

Nada entra en tu texto hasta que lo apruebas, y se quita con **Deshacer**. Mientras escribe puedes seguir con otra cosa, o
cerrar la app y continuar otro día. Lo que cambies en la historia cuenta para las escenas que faltan.

También escribe solo lo que falta en una historia tuya: crea la escena con el texto vacío, con lo que tiene que contar en sus
hechos, y pulsa «Seguir escribiendo». Lo que no hace es planear sobre una historia que ya tiene fichas o texto, ni escribir
en una que sigue un Word.

En un Mac con chip de Apple y con Gemma 4, un plan corto tarda alrededor de un minuto; el de un libro de veinte escenas, unos
veinte: piensa los capítulos y las escenas de uno en uno, y vas viendo por dónde va. Cada escena, entre tres y
cuatro. Un libro de prueba de veinte escenas y 7.600 palabras salió entero en poco más de hora y media.

Lo que sale es un primer borrador. Cuenta con reescribirlo, sobre todo si es una historia. En aquel libro cada
escena contaba algo distinto, los secretos se sabían a su tiempo y el final cerraba, pero quedaban cosas por pulir: alguien rechazaba una piedra
y luego la llevaba en el bolsillo, una marca la hacía una y se la achacaban a otro, y la pala salía en demasiadas escenas. «Pulir» te señala
parte; lo demás se ve leyendo.

### Con qué modelo escribe

En **Quién escribe** eliges entre los que tengas; si solo tienes uno, no se pregunta. De entrada escribe el mejor.

| Modelo | Qué necesita | Cómo escribe |
|---|---|---|
| **Gemma 4** (`gemma4:12b-it-qat`) | 16 GB de memoria y 7 GB de disco | Buen español y sin dar vueltas. Los poemas con medida tienen hilo |
| **Qwen 3** (`qwen3:8b`) | 5 GB de disco | Más deprisa y peor: repite, rellena y hace frases raras |

Qwen 3 hace falta siempre: es el que lee tu texto, lo revisa y te propone cosas, escriba quien escriba. Si tienes Gemma 4, es quien decide si lo que
señala Qwen es un fallo de verdad, y si lo que explica un texto se sostiene. Para tenerlo,
escribe en la Terminal (en Windows, PowerShell):

```bash
ollama pull gemma4:12b-it-qat
```

Se nota sobre todo en lo que tiene que saber por su cuenta. Para purgar un radiador, Qwen 3 mandó desconectarlo y tumbarlo; Gemma 4, apagar la
caldera, esperar a que se enfríe y abrir la llave un cuarto de vuelta.

Pero ninguno de los dos es un experto. En un artículo sobre las mareas, Gemma 4 escribió que dependen del «magnetismo», y es mentira. Por eso, lo que
explica por su cuenta se le vuelve a preguntar aparte, y tiene que decir qué falla: lo que no se cree, lo corrige, lo quita o te lo señala. Así
caza muchos errores, pero no todos: comprueba lo que no le hayas contado tú, y los pasos de un manual, uno a uno.

### Ensayos, tesis e informes

En **Nueva…**, elige «Ensayo», si defiendes algo; «Tesis», si además va por capítulos; o «Informe», si cuentas lo que hay. Añade tus documentos: Word, PDF o texto. Se copian en la carpeta `fuentes`, junto a
tu ensayo, y no salen de tu equipo. Quedan cuatro pestañas: **Escribir · Escribir con IA · Secciones · Fuentes**.

1. **Fuentes.** En un ensayo, escribe qué quieres demostrar. Selecciona una frase de un documento y pulsa «Copiar como nota»: esa frase es lo
   que podrás citar. Con las notas apoyas las ideas que sostienen el ensayo.
2. **Escribir.** Pon el cursor en una frase y pulsa, a la derecha, la nota que la respalda. Si es cosa tuya, «Lo digo yo».
3. **Escribir con IA.** Igual que con una novela: cuentas la idea, apruebas el plan y apruebas cada sección. La IA subraya tus
   documentos y solo puede citar lo que hay en ellos. En el plan ves, debajo de cada idea, las frases que la respaldan; debajo
   de cada sección, las pruebas y cuáles no ha citado. Cada sección es tan larga como dan de sí sus pruebas: para que se
   extienda más, dale más notas.
4. **Que te lo discutan.** En un ensayo, una tesis o un artículo de opinión, la IA cambia de bando e intenta echar abajo lo que defiendes, con
   tus propios documentos en la mano. Lo hace dos veces: con el plan, y con el texto acabado. Cada objeción dice a qué frase ataca, por dónde y con qué prueba.
   Marcas las que merezcan respuesta: escribe un párrafo para cada una y rehace la conclusión con lo que queda en pie. También te propone cómo
   decir lo que defiendes para que aguante. **No bloquea nada**: si no te convence, «No hace falta», y sigues. Con un texto tuyo, está en
   **Fuentes → Ponlo a prueba**.
5. **Exportar.** Word, EPUB, PDF, HTML y Markdown salen con notas al pie y bibliografía. Pon en «Cómo se cita» la referencia
   como tiene que salir: Ghostwriter no la adivina.

Lo que comprueba sin IA, y es seguro: que cada nota esté tal cual en su documento, que lo que va entre comillas sea literal y
que cada cifra lleve una cita, o tu «lo digo yo», y salga en ella. También avisa si das por probado algo que en el documento solo
afirma una persona («el concejal asegura que…») o si pones algo en boca de un documento sin citarlo. Lo que solo opina la IA, con «Revisar con IA», y es un
aviso: si la fuente apoya de verdad lo que dices, y si das algo por cierto sin citarlo.

Las objeciones también son opiniones de la IA. No puede traer una cifra que no esté en tus documentos, y se descartan las que se le podrían decir a cualquier
texto, pero alguna será floja, y un buen tribunal encontrará otras.

Lo que no hace: no ve las cifras escritas con letras («un tercio»), no lee un PDF escaneado, porque no tiene texto, y no sabe
si tus documentos dicen la verdad.

En un Mac con chip de Apple, el plan de un ensayo con tres documentos cortos tarda entre uno y cinco minutos: los lee, y si
algo no cuadra lo vuelve a pensar. Entero, con seis secciones y quien le lleve la contraria al plan y al texto, entre veinte y
veinticinco. Con documentos largos tarda más.

### Cartas, manuales, noticias, discursos y anuncios

En **Nueva…**, elige qué es, y su tipo: reclamación, correo, receta, artículo de opinión, crónica, nota de prensa, brindis, homenaje,
oferta de empleo, publicación para redes… Quedan tres pestañas: **Escribir · Escribir con IA** y la de sus partes.

- **Tus datos.** Nombres, fechas, cantidades: lo único que la IA puede dar por cierto. Salen de lo que cuentas en la idea, y añades o
  quitas los que quieras a la derecha del texto.
- **En una carta**, lo que falte sale entre corchetes, `[número de contrato]`. En la pestaña **Cartas**, «Rellenar…» lo pone en su sitio.
  Si sale una cifra, un nombre o una fecha que no has dado, te avisa; si es verdad, pulsa «Es correcto».
- **En un manual o una receta**, la IA propone los pasos y las medidas, y te pide que los compruebes. **Hazlo de verdad**: el modelo no sabe
  de electricidad ni de cocina. En las pruebas escribió instrucciones para cambiar un enchufe que eran peligrosas, y muy seguro de sí.
- **En un artículo**, avisa de las cifras, las fechas y los nombres que no son tuyos. Lo demás que dé por cierto te lo señala para que lo compruebes.
  Si hablas de lo tuyo («mi mujer y yo»), lo escribe en primera persona, y de ti solo cuenta lo que has dicho.
- **En una noticia o un discurso**, avisa también de lo que alguien dice entre comillas si no lo has contado tú.
- **En un discurso**, debajo del texto ves cuánto dura en voz alta. Al pedirlo en **Nueva…** puedes decir los minutos: «un brindis de dos
  minutos».
- **En un anuncio**, avisa de lo que promete sin que lo hayas dicho: «gratis», «garantizado», «los mejores», «últimas plazas».

**El plan de un artículo, un manual o una receta** dice qué explicará la IA en cada apartado y reparte tus datos: cada uno se cuenta una sola vez. Cámbialos
de sitio o corrige lo que quieras antes de aprobarlo.

Una noticia, una carta o un anuncio salen tan largos como dan de sí tus datos: con tres datos, tres frases. Si quieres más, cuenta más. En un artículo, lo
mismo con los apartados que llevan datos tuyos; los que solo explican algo tienen el largo que pidas.

Lo que se comprueba sin IA son las cifras, las fechas («en septiembre», «el curso anterior»), los nombres, las direcciones y los huecos.
Lo demás que se dé por cierto («desde hace varios años», «con la participación de todo el barrio») lo mira la IA, y se le escapan cosas:
lee el texto entero antes de mandarlo o publicarlo.

Una carta tarda entre uno y cinco minutos. Al exportarla, cada renglón va en su sitio y su título no sale: es solo para ti.

### Contratos, biografías, vídeos y guiones

En **Nueva…**, elige qué es y su tipo: alquiler, servicios, compraventa, préstamo, confidencialidad; memorias, semblanza, diario; pódcast;
corto, serie, obra de teatro.

**Contratos, biografías y vídeos.** Cuentas lo que sabes con tus palabras, y el plan lo reparte: cada dato, en su cláusula, su etapa o su bloque.
Antes de aprobarlo puedes cambiarlo de sitio, corregirlo o decir que no se cuente.

- **En un contrato**, solo entra lo que has dicho. Lo que falta por decidir sale como un hueco, `[qué día se paga]`, y te lo pide. Sin IA se mira que
  cada uno se llame siempre igual, que los pagos sumen el total, que el importe en letra sea el de la cifra, y que lo que dura
  vaya de la fecha en que empieza a la fecha en que acaba. **Que lo lea un abogado antes de firmarlo**: aquí se mira si cuadra, no si es legal ni si te conviene.
- **En una biografía**, el programa hace las cuentas: «a los 14 años, en 1945» tiene que cuadrar con el año en que nació. La IA no puede contar lo que
  no le has dicho; si se le escapa, el programa quita la frase cuando la ve, y no siempre la ve. Sale tan larga como dan de sí tus datos.
- **En un vídeo**, cada bloque empieza por lo que se ve y sigue con lo que se dice. La IA solo explica lo que has contado: si es una receta y no dices
  un paso, no lo pone. Debajo tienes cuánto dura en voz alta. En un pódcast, solo lo que se dice.

**Guiones.** Todo lo de una novela (personajes, lugares, secretos, línea de tiempo), pero sin narrador: lo que se ve y lo que se dice. Avisa si habla alguien
que no está en la escena. Al exportarlo, cada escena lleva su encabezado, «INT. VAGÓN – NOCHE». Es el género que peor le sale al
modelo: te da la estructura y un primer diálogo, y cuenta con reescribirlo.

### Poemas y canciones

En **Nueva…**, elige «Poema» y su forma: soneto, romance, haiku, décima, copla, lira… o verso libre. La forma se cambia cuando
quieras. Quedan tres pestañas: **Escribir · Escribir con IA · Poemas**. Un libro de poemas es una historia con varios.

- **La medida.** Al margen de cada verso salen sus sílabas y la letra de su rima; en rojo, el que no cumple su forma. A la
  derecha, el verso partido en sílabas, con sus acentos y sus sinalefas, y con cuál tiene que rimar. Si te saltas la norma
  a propósito, pulsa «Va así a propósito» y deja de avisar.
- **Las rimas.** En el botón **Rimas**: las palabras que riman con lo que pide ese verso y que lo dejan en su medida, las más
  corrientes primero, en consonante o en asonante. Pulsa una y se pone al final. También puedes buscar las de cualquier palabra.
- **Tu propia forma.** En «Formas y plan»: `forma mia "7a 11B 7a 7b 11B"`. Cada verso, sus sílabas y la letra de su rima. Está
  en [GENEROS.md](GENEROS.md#el-lenguaje-de-un-poema).
- **Escribir con IA.** Cuentas de qué va, apruebas el plan con su forma y apruebas el poema. La IA propone los versos; las sílabas
  y las rimas las cuenta Ghostwriter, que tira los que no cumplen.

Contar sílabas y buscar rimas no usa IA ni internet. Lo que no sabe Ghostwriter es si el poema es bueno. Y un verso se puede decir de
varias maneras: si el tuyo mide lo que toca con una pausa o una diéresis, lo da por bueno y te dice cómo hay que decirlo.

En un Mac con chip de Apple, un poema en verso libre tarda menos de medio minuto, y un soneto, entre ocho y once. El verso libre es lo que
mejor le sale. Con rima, la medida cuadra casi siempre, pero algunos versos salen forzados: cuenta con reescribirlos. [Gemma 4](#con-qué-modelo-escribe)
lo escribe de una vez y corrige lo que cojea, así que el poema tiene hilo; Qwen 3 va verso a verso, y a menudo lo pierde.

**Una canción** es lo mismo, con un estribillo. Pon el cursor en la estrofa que se repite y pulsa **Estribillo**: encima sale
`[Estribillo]`. Donde se vuelva a cantar, pulsa otra vez y basta con esa línea. Al exportar sale entero cada vez, y si lo cambias, cambia
en todas partes. Un corrido no lo lleva.

La IA escribe la letra entera en uno o dos minutos. **Rima poco**: si quieres rima y medida, elige una forma, como la copla; tarda lo que un
poema y pierde bastante el hilo.

### El análisis de la prosa

En **Escribir**, el botón **Análisis** enseña en números la escena del cursor, al lado del texto entero: lo largas que son las
frases y cuánto cambian, lo fácil que es de leer, cuánto diálogo hay, qué palabras repites y lo que tropieza o rima sin querer
al leerlo en voz alta. Pulsa una frase y te lleva a ella. Debajo, las escenas en una tabla, para ver cuál se sale.

No usa IA: es contar. Un número no dice si está bien, dice dónde mirar. Los tópicos, las muletillas y lo que opina la IA siguen en
«Pulir la escena».

### Las vistas gráficas

- **Escenas:** cada escena con su texto y sus hechos en lista, para revisar, aprobar lo que propone la IA y añadir
  hechos con formularios. También organiza escenas y capítulos.
- **Personajes:** el grafo de vínculos y la ficha de cada uno (psique, vínculos, relaciones, edades, secretos, dónde
  aparece), en el momento de la historia que elijas. Todo se añade con botones.
- **Línea de tiempo** («¿Cuándo y dónde pasa cada cosa?»): arriba, lo que no cuadra en frases (alguien en dos sitios,
  un viaje imposible, una fecha o una edad). Debajo, el calendario con cada escena en su día y una tabla con dónde está
  cada personaje en cada escena, como en el libro o por fecha.
- **Flujo** («¿Qué lleva a qué?»): tus escenas como un diagrama de decisiones, con flechas que dicen por qué una lleva a
  otra y, en punteado, los caminos que la historia podría tomar. Mira [El flujo](#el-flujo-y-los-caminos-posibles).
- **Trama** («¿Qué promete tu historia y qué sabe quien lee?»): arriba, lo que queda suelto. Debajo, una tarjeta por
  pregunta de la historia (dónde se plantea, avanza y se responde), por secreto (cuándo se entera el lector y por quién)
  y por objeto (por qué manos pasa). «Ver como tabla» lo enseña en una rejilla de escenas.
- **Reglas** («¿Cómo funciona tu mundo?»): arriba, lo que ocurre sin causa o choca con una regla. Eliges un momento del
  libro y ves el grafo (qué provoca qué, qué ha pasado y qué debería pasar), tus reglas escritas en frases y, a la
  derecha, qué viene ahora. Pulsa una caja para ver qué pasaría si ocurriera en ese momento.
- **Evaluar** («¿Y si…?»): cuentas una idea y te dice si cabe en tu novela, qué choca y qué otros caminos hay, sin cambiar
  nada. Mira [Evaluar una idea](#evaluar-una-idea).
- **Grafo** (la historia entera, para recorrerla): cada escena, personaje, lugar, objeto, secreto o hilo es un punto, y
  al pulsarlo ves su ficha y con qué se une. Mira [El grafo](#el-grafo).

Desde cualquiera de ellas, un enlace a una escena te lleva a ella en Escribir. **Más ▾** tiene la lectura con IA,
**Preguntar sobre la historia…**, **Nueva saga…** y exportar a Word o a EPUB.

### El flujo y los caminos posibles

La pestaña **Flujo** dibuja el libro de arriba abajo, en el orden en que se lee:

- **Cajas:** azul, una escena; naranja, una escena con un giro (alguien muere, se entera de un secreto o lo cuenta, se
  destruye algo); amarillo, una pregunta de la trama. Al final, «Fin» y las preguntas que quedan sin responder.
- **Flechas de línea continua, lo escrito:** salen de donde alguien se entera de algo y llegan a donde lo usa, de donde
  se coge un objeto a donde se da, de una causa a su efecto según tus reglas, y de una pregunta a su respuesta. Si a una
  escena no la trae nada de eso, la flecha es más tenue: solo sigue a otra.
- **Líneas punteadas, lo que podría pasar:** caminos para ti. Salen de lo que ya has anotado, sin IA: «¿Y si Julia no
  muere?», «¿Y si Vidal le cuenta a Clara que…?», lo que tus reglas dicen que debería pasar y no pasa, y las preguntas
  que se quedan sin responder. La flecha punteada llega a la escena que habría que cambiar o, si encaja, a la siguiente.

Ves como mucho seis caminos a la vez, variados. Pulsa una escena para ver los suyos, o un camino para ver qué escenas
tendrías que cambiar y por qué. Con cada camino puedes:

- **Probarlo en un borrador:** abre una copia aparte con ese hecho ya cambiado y te dice qué escenas reescribir. Tu
  historia se queda como está, y el texto lo escribes tú.
- **Apuntarlo:** lo deja como pendiente en su escena.
- **No me interesa:** lo quita de la vista. Se puede recuperar.

**Pedir ideas a la IA** añade los caminos que se le ocurren al modelo de tu equipo desde esa escena, también en punteado.
Un camino solo mira este libro: si es de una saga y lo pruebas, a los libros que dependan de ese cambio les llega el aviso
mientras estés en el borrador.

### Evaluar una idea

Escribe en **Evaluar** algo que se te haya ocurrido («Vidal devuelve la maquinaria»), di detrás de qué escena iría y pulsa
**Evaluar la idea**. También vale un trozo ya escrito, una escena o la obra entera. El resultado va por partes:

- **Lo que he entendido**, en casillas. Si algo no es así, quítalo y pulsa «Es así: evalúala con esto».
- **Lo que se puede comprobar:** contradicciones y huecos, con enlaces a las escenas que lo prueban.
- **Criterio de editor:** opiniones y preguntas. Puedes no estar de acuerdo.
- **Riesgos y costumbres:** en qué se aparta de lo habitual, o si es lo que cualquiera esperaría. No es un error.
- **Otras posibilidades**, ya probadas: ninguna contradice lo escrito.

Si te gusta, **Llevarla a una escena…** la añade con sus hechos (y se puede deshacer). Con «Cambiar la idea» pruebas otra versión y
ves qué se ha resuelto. Todo queda en «Lo que ya has evaluado».

**¿Qué podría venir?**, o **¿Y ahora?** en la cinta, propone pasos para seguir desde una escena. Lo que hay debajo está en
[MOTORES.md](MOTORES.md).

### La cinta de opciones

Encima del texto, todas las opciones del editor están en una cinta con pestañas, como en Word. A la derecha eliges
qué editas (**Texto** o **Fichas y reglas**) y guardas. Doble clic en una pestaña, o la flecha ⌃, oculta la cinta.

| Pestaña | Grupos |
|---|---|
| **Inicio** | Prosa (Cursiva, Diálogo, Nota, Soliloquio) · Estructura (Escena aquí, Capítulo aquí) · Anotar (Cuándo, Dónde, Quién, Muere, Descubre, Más…) · Buscar (Buscar, Reemplazar) |
| **Insertar** | Novela (Escena aquí, Capítulo aquí, Nota) · Prosa (Raya) · Contenido (Imagen, Texto de archivo) |
| **Anotar** | La escena (Cuándo, Dónde, Quién está) · Personajes (Edad, Muere, Descubre, Miente, Soliloquio) · Más (Otro hecho, Nueva ficha) |
| **Vista** | Ver (Vista previa, Modo zen) · Opciones (Modo noche, Sincronizar scroll, Guardar solo, Contar palabras, Contar caracteres, Ajustes…) · Ayuda (Atajos) |
| **Archivo** | Guardar · Versiones (Guardar versión, Versiones, Borradores) · Copia fuera del equipo (Copia de seguridad, Recuperar) · Exportar como (PDF, Word, EPUB, Markdown, HTML, HTML con estilo), sin anotaciones ni notas |

Qué hace cada cosa:

- **Cursiva** (Cmd+I): énfasis, pensamientos, títulos de obras. **Diálogo / Raya** (Alt+-): al empezar la línea abre el
  diálogo y convierte un guion en raya; dentro, abre o cierra el inciso. **Nota** (Cmd+/): para ti; el lector no la ve
  y no sale al exportar. **Soliloquio:** un personaje habla para sí o dice un aparte; lo que revela lo
  sabe el lector, pero ningún otro personaje. **Miente:** alguien cuenta sobre un secreto algo que no es verdad; quien lo
  oye se lo cree hasta que se entera. En **Otro hecho** está también «Dos nombres son la misma persona».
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

Tus historias son archivos normales en tu carpeta; Ghostwriter solo las copia a otro sitio si tú se lo pides
([Versiones y copias](#versiones-y-copias)). Vim y Emacs cubren lo básico.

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

### Versiones y copias

Ghostwriter guarda versiones de cada historia y puede copiarlas fuera del equipo, por si se estropea. Todo está en
**Archivo** (en la cinta) y en **Más ▾ → Versiones**.

- **Guardar versión:** guarda cómo está ahora la historia, con un nombre («Primer borrador», «Tras las correcciones»).
  Mientras trabajas, Ghostwriter guarda además una versión automática cada media hora.
- **Versiones:** la lista, de la más nueva a la más vieja.
  - **Comparar con ahora** enseña qué escenas cambiaron y, en cada una, las frases que ya no están (en rojo) y las
    nuevas (en verde), además de las anotaciones y las fichas.
  - **Volver a esta** deja la historia como estaba entonces. Lo que tenías se guarda antes como versión («Antes de
    volver a…»), así que no pierdes nada. Deshacer empieza de cero después de volver.
- **Borradores:** una copia aparte de la historia para probar otro final u otro capítulo sin tocar la principal.
  - Pasas de uno a otro con el selector del panel; lo que tenías se guarda antes. Mientras estás en uno, arriba se ve
    «Borrador: …».
  - **Quedarme con este borrador** lo convierte en la historia principal; la de antes queda en sus versiones.
  - **Borrar un borrador** lo borra con sus versiones, también de la copia de seguridad, y no se puede deshacer.
- **Copia de seguridad:** elige una carpeta que no esté solo en este equipo: iCloud Drive, Dropbox, Google Drive o un
  disco externo (Ghostwriter propone los que encuentra). Si quieres, añade también un repositorio privado y vacío de
  GitHub u otro servicio; tiene que aceptar subidas sin pedir contraseña, por ejemplo con una clave SSH.
  - Ghostwriter copia ahí todas las versiones y borradores cada vez que se guarda una versión, la tuya o la automática.
  - En la carpeta deja una subcarpeta `Ghostwriter` con un archivo `.versiones.bundle` por historia (todas sus
    versiones) y, en `textos/`, una copia normal de los textos que se abre sin Ghostwriter.
- **Aviso:** arriba sale «⚠ Sin copia», «⚠ La copia falló» o «⚠ Copia antigua» (más de tres días con cambios sin
  copiar). Pulsarlo abre la copia de seguridad.
- **Recuperar:** en un equipo nuevo, instala Ghostwriter y abre **Más ▾ → Recuperar una copia…** (o el botón que sale
  cuando no hay historias). Elige la carpeta o pega la dirección del repositorio, pulsa «Buscar historias» y luego
  «Recuperar». La historia vuelve con todas sus versiones y borradores. Nunca pisa una historia que ya tengas.

Por debajo, las versiones se guardan con git, en la carpeta oculta `.ghostwriter/versiones` de tus historias; no
tienes que usarlo nunca. Si el Mac no tiene las herramientas de Apple que traen git, el panel ofrece instalarlas
(gratis, unos minutos).

En una historia que sigue un Word, el texto es de solo lectura (se escribe en Word) y las anotaciones van en
«Fichas y reglas».

## El grafo

Ghostwriter lee tu historia como un grafo de grafos: siete capas (estructura, tiempo, lugares, personajes, objetos,
quién sabe qué, trama y causas) que comparten puntos. Una escena está en todas: en su capítulo, en el tiempo, en un
lugar, con unos personajes. No hay nada que rellenar aparte: sale de tus fichas y de las anotaciones del texto.

- **Recorrer.** Pulsa un punto o un enlace del panel para ir a él, y ← para volver. El panel de una escena dice quién
  está, dónde, cuándo, qué pasa en ella y cómo está todo al empezar. El de un personaje, un objeto, un secreto o un hilo
  dice en qué escenas sale y qué cambia. Entre dos personajes, qué sienten y en qué escena cambia.
- **Buscar** por nombre (o con la tecla `/`), quedarte con un **periodo** («Del 1990 al 2005»; lo que no se puede fechar
  se queda) y ocultar **Capas**, que se recuerda en cada historia.
- **¿Qué depende de esto?** Si cambias una escena o una ficha, qué escenas releer y por qué: quién vuelve a salir después
  de morir, quién lleva más tarde un objeto, quién ya sabía un secreto. No cambia nada: es una lista para ti.
- **Qué cambió**: los hechos que has añadido o quitado desde la última versión guardada (o desde otra que elijas), qué
  escenas releer por ello y qué contradicciones aparecen o se arreglan. Reescribir una frase sin tocar los hechos no
  cuenta. **Su historia**, en una ficha, dice cómo ha cambiado de versión en versión. Las dos necesitan
  [versiones guardadas](#versiones-y-copias).
- **Exportar** lo que ves: Mermaid, DOT (Graphviz), GraphML (yEd, Gephi, Cytoscape), JSON-LD o texto.

Solo sabe lo que está anotado. Una escena sin anotaciones es un punto suelto, y «¿Qué depende de esto?» no ve lo que
el texto da a entender sin decirlo.

### Preguntar sobre la historia

**Más ▾ → Preguntar sobre la historia…** (o **Preguntar…** en el Grafo) contesta preguntas con tus palabras: «¿Quién
sabe lo de la venta antes de la escena 13?», «¿Qué tendría que releer si Julia no muere?». Contesta un modelo de tu
equipo (`qwen3:8b`, con Ollama abierto): la historia no sale de él. Solo lee; no puede cambiar nada.

Mientras contesta ves qué mira. Antes de dar por buena una respuesta, el programa le enseña las escenas que cita, con su
texto, y le hace corregir lo que no existe. Los nombres y las escenas de la respuesta son enlaces al Grafo, para que lo
compruebes. Suele tardar menos de medio minuto; con **Pensarlo más**, alrededor de un minuto, y acierta más con los porqués.

Aun así es un modelo pequeño y se equivoca, sobre todo en los matices: puede decir «bastante» donde era «ciega», dejarse
algo o contestar distinto a la misma pregunta hecha de otra forma. Fíate más de lo que dice el Grafo que de cómo lo
cuenta. También funciona en la terminal: `.venv/bin/python -m ghostwriter preguntar valdemora.ghost "¿Cuándo muere Julia?"`.

## Sagas: varios libros de una obra

Una saga junta varias historias como libros de una misma obra y comprueba que encajan. Los libros se enlazan **por el
nombre**: la Clara del segundo es la Clara del primero, con lo que sabía, lo que llevaba y a quién conocía al acabar.

**Más ▾ → Nueva saga…** te deja marcar los libros en el orden en que se leen. Después, al abrir la saga, **Libros** enseña
tres cosas:

- **Los libros en orden.** Arrástralos para cambiarlos de sitio, o usa las flechas. **+ Añadir un libro** pone otro al
  final, y **Quitar de la saga** lo saca sin borrarlo. **Otro mundo…** es para un sueño o una versión alternativa: usa los
  mismos nombres, pero no se compara con los demás.
- **Lo que no encaja entre ellos**: alguien que muere en el primero y sale en el segundo, un objeto que cambia de manos
  entre dos libros, lo que un libro da por sabido al empezar y no es así. Un botón te lleva a cada escena.
- **Quién es quién**: en qué libros sale cada personaje, lugar, objeto, secreto y pregunta de la trama. Si dos se llaman
  igual y no son el mismo, **Es otra persona** los separa. Si es el mismo con otro nombre, **Es la misma persona que…** los
  une, y cuando dos nombres se parecen («Clara» y «Clara Ibarra») te lo pregunta.

Si lo que choca está entero dentro de un libro, lo dice la tarjeta de ese libro («1 contradicción en este libro»): ábrelo
para verla y arreglarla.

**Los libros se avisan entre ellos.** Cada libro usa cosas de los demás: quién sigue vivo, quién lleva qué, quién sabe qué,
qué preguntas siguen abiertas. Cuando cambias una en un libro, se enteran los que la usan, y solo esos:

- **Al guardar**, una tarjeta te dice a qué libros afecta lo que acabas de cambiar, con un botón que te lleva a la escena. En
  rojo si choca con ellos; en ámbar si no es un error, pero hay algo que conviene releer.
- **En el libro afectado**, el aviso se queda esperando («1 aviso de otro libro», arriba) hasta que lo abras, aunque sea
  otro día. También lo dice su tarjeta en la saga.
- **Se va solo** si lo arreglas o lo deshaces, en cualquiera de los dos libros. Si no era un error, pulsa **Visto**.

Cambiar una frase sin tocar sus hechos no avisa a nadie. Y no importa cómo cambie el libro: en el editor, en Word, al
deshacer o fuera de Ghostwriter. La primera vez que se abre una saga no hay con qué comparar, así que se empieza a avisar
desde ahí. Lo que ya se ha avisado se guarda en la carpeta `.ghostwriter`, no en tus libros.

Dos personas que se llaman igual cuentan como una. Si algo no cuadra, la saga te lo **pregunta**: porque en un libro tendría
dos años, o porque en uno el texto lo llama Rodrigo Peña y en otro Rodrigo Montealbán. Contestas **Son dos personas** o **Es
la misma**, y no vuelve a preguntarlo. Si nada las distingue (ni fechas ni apellidos), no puede saberlo: dilo tú en «Quién es
quién».

Todo se puede deshacer, y nada de esto cambia tus libros: cada uno sigue siendo su propia historia, con su texto, sus
avisos y sus versiones. Para escribir, ábrelo; arriba dice de qué saga es, y sus avisos con los demás salen como «Entre
libros». Lo que un libro deja sin explicar y otro de la saga explica (una pregunta que se cierra tres libros después) no
sale como aviso. Un cambio que impediría leer los libros juntos no se guarda. Y si falta un libro o tiene un error, la saga se abre
igual y dice cuál es.

El **Grafo** de una saga tiene todos sus libros a la vez: la ficha de un personaje dice qué le pasa en cada uno, y «¿Qué
depende de esto?» sigue de un libro al siguiente. A quien cambia de nombre lo encuentras por cualquiera de ellos. Las escenas llevan delante su libro: la 3 del segundo es la `L2-3`.

La pantalla escribe un archivo `.saga` de texto, que también puedes cambiar a mano (tus comentarios se conservan):

```
saga "Crónicas de Valdemora"
libro "valdemora.ghost"
libro "maquinaria.ghost"
libro "cuentos.ghost" mundo Sueño    # pasa en otro mundo: no se compara con los demás
distinto Clara en 2                  # la Clara del libro 2 es otra persona
mismo Clara "Clara Ibarra"           # Clara Ibarra es Clara con otro nombre
mismo Julia en 2                     # la Julia del libro 2 es la de siempre: que no lo pregunte
```

El ejemplo es `cronicas.saga`: «Las horas de Valdemora» y `maquinaria.ghost`, una continuación de 6 escenas. Tiene dos
fallos entre libros puestos a propósito: Julia pone la mesa en el segundo aunque murió en el primero, y Tomás lleva una
llave que tenía Clara (de este salen dos avisos).

Hay otro más largo, `dos-caminos/dos-caminos.saga`: siete libros breves, sin fallos, con uno que pasa antes que el primero
y personajes que cambian de nombre. Las situaciones recuerdan a propósito a *En busca del tiempo perdido*; el texto es
original.

## Detalle de las vistas

```bash
.venv/bin/python -m ghostwriter app
```

Abre http://localhost:8420. Muestra las historias `.ghost` y los manuscritos `.md` de la carpeta (o de la que
indiques: `-m ghostwriter app mi_novela`). Solo responde a tu equipo. Los cambios se guardan al momento, y «Deshacer»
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
- **Exportar a EPUB** crea un libro electrónico para Apple Books, Kobo, Google Play Libros o cualquier lector: portada
  con el título y el autor (te lo pide la primera vez y lo recuerda), índice, un archivo por capítulo, `* * *` entre
  escenas, cursivas, citas, listas y las imágenes de la carpeta `imagenes`. La raya de diálogo no se separa de su
  palabra al cambiar de línea. Lo que va antes de la primera escena (una dedicatoria, un epígrafe) también sale. Las
  imágenes de internet no caben en un EPUB, y las que no son PNG, JPEG, GIF ni WebP (las fotos HEIC del iPhone, por
  ejemplo) no las abren los lectores: en su lugar va su texto, y la app te avisa. El libro pasa
  [epubcheck](https://github.com/w3c/epubcheck), el validador que usan las tiendas.
- **Buscar relaciones con IA** solo propone las que una frase nombra de forma explícita, así que se deja algunas.
- **Buscar emociones con IA** propone una por personaje y escena. La psique no: la decides tú.
- **Buscar hilos, objetos y muertes con IA** (en Trama) los propone, con heridas y color de ojos y pelo, para que los apruebes.
  Rechazar un hilo o un objeto quita también lo propuesto que dependía de él. No propone reglas ni sucesos.

## Uso en la terminal

```bash
.venv/bin/python -m ghostwriter revisar valdemora.ghost
.venv/bin/python -m ghostwriter estado valdemora.ghost 9
.venv/bin/python -m ghostwriter exportar valdemora.ghost --autor "Tu nombre"
```

`exportar` guarda el `.epub` junto a la historia; `--como word` saca un `.docx` y `--salida` elige dónde guardarlo.

El grafo, las sagas y las preguntas también tienen su orden:

```bash
.venv/bin/python -m ghostwriter grafo valdemora.ghost ficha personaje:Clara
.venv/bin/python -m ghostwriter grafo valdemora.ghost capa personajes --formato dot
.venv/bin/python -m ghostwriter preguntar cronicas.saga "¿Qué no encaja entre los libros?" --consultas
```

`genero` enseña qué clases de texto conoce Ghostwriter; `genero fabula`, con qué se escribe una, y
`genero --para "un cuento irónico de dos páginas"`, cuál te propone ([más](GENEROS.md#de-lo-general-a-lo-particular)).

`evaluar`, `validar`, `predecir`, `estilo`, `continuar`, `variar`, `comparar` y `aprender` son de los tres motores: están en
[MOTORES.md](MOTORES.md#en-la-terminal).

Funciona con Python 3.9 o más nuevo. Para cambiar el código, empieza por [MANTENER.md](MANTENER.md).

## El arnés: escribir con un modelo

Ghostwriter también sirve de arnés para que una IA escriba una novela, como Lean sirve a los modelos que demuestran
teoremas: el modelo propone y el núcleo comprueba. El modelo declara el mundo y el plan del libro, con lo que debe
contar cada escena (`debe`); para cada escena pide el estado (quién está dónde, qué sabe cada uno, qué sabe el lector),
la escribe con sus anotaciones y el núcleo le contesta qué choca, qué queda sin explicar y qué le falta del plan. Lo
que no se puede leer no se guarda.

Se usa como servidor MCP o desde la terminal, en JSON. Las instrucciones para el modelo, con un ejemplo, están en
[ARNES.md](ARNES.md). Los proyectos son un `.ghost` y un `.md` normales: se abren en la app, y su «Deshacer» deshace lo
que haya escrito el modelo.

El modelo tiene que correr en tu equipo, como el resto de la IA de Ghostwriter: un programa de IA local lo arranca
con `.venv/bin/python -m ghostwriter arnes ~/Documents/Ghostwriter mcp`. No lo conectes a un asistente que funcione en
internet: tu novela saldría del equipo.

El núcleo garantiza que la historia no se contradiga. Para la prosa hay tres revisiones más, que el modelo tiene que
cerrar antes de que el libro cuente como terminado:

- **Estilo, sin IA**, en cada `escribir`: palabras repetidas muy cerca, frases hechas (las que repiten los modelos de
  lenguaje, como «un escalofrío le recorrió»), muletillas que vuelven en el libro, frases todas del mismo largo, tres
  frases seguidas que empiezan igual, adverbios en -mente, verbos de habla rebuscados, el «como ya sabes» en un
  diálogo, demasiados gestos del cuerpo, y fórmulas que vuelven en tres escenas o más.
- **El auditor**, con un modelo local distinto del que escribe: si la escena cuenta lo que dicen sus anotaciones (si
  anota `muere Andrés` y Andrés solo se marcha, lo dice) y si cuenta algo que nadie anotó, como un personaje que ya
  sabe un secreto. Con Gemma 4 apunta además qué deja hecho cada escena y lo compara con las de antes, y mira si lo que
  hizo «alguien» se llega a saber.
- **El crítico**, con el mismo modelo local: lo que un editor marcaría en rojo (decir en vez de mostrar, explicar de
  más, diálogo artificial, imágenes gastadas, finales que resumen, relleno).

Cada hallazgo lleva una cita literal de la escena; si la cita no está en el texto, se tira. El auditor y el crítico
piden además una segunda opinión al modelo, con sus probabilidades, y se callan si no está claro. Un hallazgo se cierra
reescribiendo la escena o con «descartar» y un motivo, que queda escrito. En la app, lo mismo está en el Editor, en
«Pulir la escena». El modelo que revisa se cambia con la variable `GHOSTWRITER_REVISOR` (por defecto, el de la IA).

Esto ayuda, pero no garantiza un libro bueno: el crítico local acierta en lo evidente y a veces marca cosas que
funcionan. Por eso se puede descartar.

### El escritor local

El escritor es [un modelo de tu equipo](#con-qué-modelo-escribe), con Ollama, que escribe a través del arnés. En la app va por pasos, con tu
aprobación ([Escribir con IA](#escribir-con-ia)). Desde la terminal escribe el libro de principio a fin, sin parar:

```
.venv/bin/python -m ghostwriter escribir ~/Documents/Ghostwriter piano --idea "Una afinadora de pianos llega en invierno a un balneario cerrado…" --escenas 6
```

1. **El plan.** El modelo propone personajes, lugares, secretos, preguntas, objetos, capítulos y escenas. Antes de
   escribir una línea, el núcleo comprueba el plan entero, como si cada escena ya contara lo que le toca: alguien que
   revela lo que no sabe, un padre más joven que su hija, un muerto que vuelve, una pregunta que nadie responde, un
   secreto que el lector nunca sabrá… Si una escena deja un misterio que el plan no resuelve («han arrancado una página»), se decide
   quién fue y en qué escena se sabe. Lo que falla vuelve al modelo con las palabras del núcleo, y el modelo corrige.
   Con más de ocho escenas, va por pasos: quién sale, los capítulos y, una a una, las escenas. El programa reparte los sitios, las
   situaciones y los secretos, lleva la cuenta de quién tiene cada objeto, y devuelve la escena que repite otra o contradice la suya.
2. **Las escenas, en orden.** El modelo escribe solo la prosa, con lo que sabe y lleva cada personaje y el final de la
   escena anterior. Las anotaciones las pone el programa a partir del plan, así que la escena cumple lo que debe. El
   estilo y las pistas (alguien presente a quien el texto no nombra) vuelven al modelo: lo que tiene su frase (una
   palabra repetida, una frase hecha) se arregla frase a frase, y lo que es de toda la escena, reescribiéndola. El
   arreglo solo se queda si mejora.
3. **La revisión.** El auditor y el crítico leen cada escena; lo que señalan vuelve al modelo para otra reescritura.
   Lo que quede abierto lo ves en la app, en «Pulir la escena», para decidir tú.

En qué país y época pasa queda en el comentario `# mundo:`. Lo que pasó antes del libro, en `trasfondo`,
con su fecha, y los detalles que no cambian, en `dato`. Se le recuerdan al modelo en cada escena, y si el texto da otra fecha, avisa.
También se le dicen las imágenes que ya han salido en muchas escenas («hoja» y «mesa»), para que cuente las cosas de otra manera.

El plan queda en el `.ghost` con comentarios (la idea, quién es cada uno, qué pasa en cada escena y mientras qué). Puedes cambiarlo en
la app y volver a llamar al escritor sin `--idea`: sigue donde lo dejó y escribe solo lo que falta. Todo lo que escribe
se deshace con «Deshacer». Opciones: `--palabras` por escena (500), `--sin-revision` (más rápido, sin auditor ni
crítico), `--rondas` de arreglos por escena (2) y `--modelo`. Nada sale del equipo: habla solo con Ollama en `localhost`.

Un modelo que cabe en un portátil escribe una historia coherente, porque el núcleo no le deja otra, pero no un libro bueno.
Tómalo como un primer borrador que se puede leer y corregir.

## Extraer hechos con IA (en local)

Necesita [Ollama](https://ollama.com) abierto con el modelo `qwen3:8b`. El manuscrito no sale del equipo.

```bash
.venv/bin/python -m ghostwriter proponer valdemora.md --base valdemora.ghost
.venv/bin/python -m ghostwriter aprobar valdemora.propuesta.ghost
.venv/bin/python -m ghostwriter revisar valdemora.propuesta.ghost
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
| `genero terror` | Qué clase de texto es: `novela`, `relato`, `ensayo`, `tesis`, `informe`, `carta`, `manual`, `articulo`, `noticia`, `discurso`, `anuncio`, `poema`, `cancion` o [uno de sus tipos](GENEROS.md#de-lo-general-a-lo-particular). Va en la primera línea; sin ella, es una novela. Las órdenes de los que no son novelas están en [GENEROS.md](GENEROS.md#el-lenguaje-de-un-ensayo) |
| `pide tono "irónico"` | Cómo quieres el texto: `tono`, `voz`, `estilo`, `registro`, `proposito`, `palabras`… Dentro de una escena, solo para ella |
| `historia "título"` · `manuscrito "valdemora.md"` | Título y texto donde se buscan las citas |
| `personaje Marta [nace 1992-05-02]` | La fecha puede ser año, mes o día, o aproximada: `nace hacia 1992` |
| `lugar Café [en Madrid]` | Un lugar puede estar dentro de otro |
| `viaje Madrid Lima 12h` | Duración mínima, en ambos sentidos |
| `secreto hermanos "descripción"` | Algo que se puede saber o ignorar |
| `sabe Luis hermanos [desde 2010-06]` | Lo sabe desde el principio, o desde esa fecha |
| `dato Marta "color de los ojos" "negros"` | Algo que no cambia solo, de un personaje, lugar u objeto |
| `relacion Marta "hermana de" Luis` | Relación; dentro de una escena, vale desde ella |
| `institucion Banco "el banco del pueblo"` | Una empresa, un ejército, una familia. Puede tener relaciones: `relacion Luis "trabaja en" Banco` |
| `tema culpa "lo que se hereda sin haberlo hecho"` | De qué trata el libro; las escenas lo tocan con `trata` |
| `narra Marta` | Quién cuenta el libro, si no es alguien de fuera |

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

En un trasfondo no van `debe`, hilos, `lector`, `presenta`, `soliloquio`, `aparte`, `menciona` ni `mismo`: son cosas
del libro. Una mentira sí (`version … a …`), si dices a quién se la contaron.

Dentro de `escena ID "título"`:

| Línea | Significado |
|---|---|
| `cuando 2026-05-01 [18:00]` · `dura 1h` | Fecha e inicio; duración |
| `cuando 11-18` · `dia lunes` | Una fecha sin decir el año; el día de la semana |
| `cuando hacia 1990` | Más o menos: de 1988 a 1992. `hacia 1990-05` es de abril a junio; `hacia 1990-05-12`, tres días antes o después |
| `cuando antes de 1990` · `cuando después de 1990` · `cuando entre 1988 y 1990` | Una fecha abierta o un intervalo |
| `dato Marta "color de los ojos" "negros"` | Lo que dice el texto aquí |
| `cambia Marta "color de los ojos" "azules" [porque "lentillas"]` | Desde aquí es otra cosa |
| `tras 5 [al menos 2h] [como mucho 1d]` | Orden respecto a otra escena |
| `durante 5` | Empieza mientras pasa la escena 5 |
| `en Café` · `presentes Marta, Luis` | Lugar y personajes |
| `edad Marta 34` | Edad que afirma el texto |
| `descubre Marta hermanos` | Se entera por primera vez |
| `menciona Marta hermanos` | Demuestra que ya lo sabe |
| `revela Marta hermanos a Inés` | Lo sabe y se lo cuenta a otro |
| `soliloquio Marta [hermanos]` | Habla para sí; lo que revela lo sabe el lector, nadie más |
| `aparte Marta [hermanos]` | Lo dice delante de otros sin que lo oigan; lo sabe el lector, nadie más |
| `version Luis soborno "el dinero era de una herencia" a Marta` | Le cuenta algo que no es la verdad del secreto. Sin `a`, se lo cuenta solo al lector |
| `narra Marta` | Se cuenta por los ojos de Marta. Antes de las escenas vale para todo el libro. Avisa si no está en la escena o si se oye lo que piensa otro |
| `trata culpa` | La escena toca un tema de los tuyos |
| `mismo Luis Desconocido` | Aquí se descubre que dos nombres son la misma persona |
| `intencional lugar "es un sueño"` | Acepta un choque (`tiempo`, `edad`, `lugar`, `conocimiento`, `vida`, `dato`, `identidad`, `narrador`) |
| `pendiente "texto"` | Hueco de trama por resolver |
| `debe muere Luis` | El plan: lo que la escena tiene que contar. No es cierto hasta que el texto lo anote; mientras, queda pendiente |

Cualquier hecho admite una cita al final: `edad Marta 34 | "Sopló treinta y cuatro velas"`.
`#` inicia un comentario. Dos son especiales: `#?` al final de un hecho dice que se deduce y nadie lo ha aprobado; `#??`, que no
es seguro.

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
`no`, `entonces`, `->`. `intencional ley "motivo"` en la escena acepta el choque.

Tus leyes pasan por el mismo motor lógico que las reglas de fábrica, con tres resultados:

- **Contradicción**: la ley choca con algo que has escrito y no hay ningún orden de las escenas que lo evite. Se citan
  las líneas justas que chocan, y la ley es una de ellas.
- **Sin explicar**: la ley pide algo que nadie ha contado (que sepa un secreto, que tenga un objeto), o solo falla si
  las escenas van en el orden del libro. Como en el resto del núcleo, quien no consta que se enterara de un secreto no
  lo sabe.
- **Por demostrar**: lo que la ley dice que debe pasar y aún no ha pasado.

Una ley que se cumple también sirve para deducir: con `ley torre : ∀ p, en p Torre → edad p = 20`, una escena sin fecha
en la torre queda situada en el año en que esa persona los tiene.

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
- La verdad es lo que dice la ficha del secreto. Con `version`, quien ya sabe la verdad miente y quien no la sabe se
  equivoca: lo decide el núcleo, no hace falta decirlo. Quien la oye se la cree hasta que se entera de la verdad, y no
  cuenta como que lo sabe: si después habla del secreto, avisa («solo consta lo que le contó Vidal en la escena 9»).
  También avisa si alguien le cuenta a la misma persona dos versiones distintas. Con el lector pasa igual, en el orden
  del libro. En el ejemplo, Vidal le miente a Clara en la escena 9.
- `mismo` vale para toda la historia, también para las escenas de antes: si son la misma persona, no pueden estar en dos
  sitios a la vez, ni juntos en una escena (salvo en la que se descubre), ni tener dos edades, ni volver uno después de
  que muera el otro; y lo que sabe o lleva uno lo sabe y lo lleva el otro. El lector no lo sabe hasta esa escena. En el
  ejemplo, el forastero de la escena 1 resulta ser Vidal en la 22.
- Usar un objeto que no había salido antes en el libro avisa: parece caído del cielo.
- Las presentaciones solo se revisan si usas `presenta` al menos una vez.
- Una herida sin curar no avisa; el Médium la recuerda en cada escena.

- Las reglas siguen la cronología. Si algo debía pasar y no pasa en todo el libro, queda como pendiente.
- Avisa si pasa algo que una regla impide, o si no ha pasado nada de lo que lo provoca. Un `porque` lo explica.
- Lo que Reglas dice que viene ahora sale solo de tus reglas: son consecuencias lógicas. Las probabilidades son cosa de
  Evaluar, y ahí se dice que lo son.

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

MIT. Ver [LICENSE](LICENSE). El diccionario de rimas sale del de LibreOffice y tiene la suya, MPL 2.0: está en
[LICENCIA.md](ghostwriter/verso/palabras/LICENCIA.md).
