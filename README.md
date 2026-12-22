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
   Documentos/Ghostwriter (la primera vez trae el ejemplo «La sal de Ordaz», y macOS pide permiso para usar Documentos).

La app abre la página en tu navegador. El programa se cierra solo unos cinco minutos después de cerrar la página,
salvo que la IA esté leyendo. Si algo falla, el detalle está en `~/Library/Logs/Ghostwriter.log`. Si mueves la carpeta,
vuelve a abrir `instalar.command`.

## Ejemplo completo

`ordaz.md` y `ordaz.ghost` («La sal de Ordaz») son un relato de 16 escenas en 7 capítulos que usa todas las opciones: cada orden del
lenguaje, los siete tipos de psique, hilos, objetos, secretos, el lector, reglas del mundo, fechas sin año, un salto
atrás y un sueño. Ábrelo para ver qué enseña cada vista. Tiene tres fallos puestos a propósito, comentados en el
`.ghost`, para que veas los avisos:

- Elena está en el puerto de Ordaz a las 10:30 y en una notaría de Bilbao a las 11:00, con dos horas de viaje.
- Lo que Elena siente por Iván pasa de 0 a 3 sin explicación.
- Iván usa un cuaderno que no había salido antes en el libro.

## Interfaz

```bash
.venv/bin/python interfaz.py
```

Abre http://localhost:8420. Muestra las historias `.ghost` y los manuscritos `.md` de la carpeta (o de la que
indiques: `interfaz.py mi_novela`). Solo responde a tu equipo. Los cambios se guardan al momento, y «Deshacer»
recuerda los últimos 200 de cada historia aunque cierres el programa (están en la carpeta `.ghostwriter`).

- **Texto:** lee y edita cada escena, revisa sus hechos, indica cuándo ocurre y pide a la IA que busque hechos.
- **Mapa:** quién está en cada escena y dónde.
- **Personajes:** vínculos, psique y arco de cada uno, en el momento de la historia que elijas.
- **Trama:** hilos abiertos y cerrados, lo que sabe el lector y dónde está cada objeto.
- **Reglas:** el grafo de cómo funciona tu mundo. Pulsa un suceso para ver qué pasaría si ocurriera en ese momento.
  El ejemplo «La sal de Ordaz» tiene unas cuantas.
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
  uno a otro. Pulsa el nombre de un capítulo para renombrarlo.
- **Organizar** mueve, renombra o borra una escena, o la cambia de capítulo. Se renumeran las demás y sus hechos las siguen.
  Una escena nueva entra en el capítulo de la de antes.
- **Exportar a Word** crea un `.docx` con el texto. `*cursiva*` y `**negrita**` se convierten.
- **Buscar relaciones con IA** solo propone las que una frase nombra de forma explícita, así que se deja algunas.
- **Buscar emociones con IA** propone una por personaje y escena. La psique no: la decides tú.
- **Buscar hilos, objetos y muertes con IA** (en Trama) los propone, con heridas y color de ojos y pelo, para que los apruebes.
  Rechazar un hilo o un objeto quita también lo propuesto que dependía de él. No propone reglas ni sucesos.

## Uso en la terminal

```bash
.venv/bin/python ghostwriter.py revisar ordaz.ghost
.venv/bin/python ghostwriter.py estado ordaz.ghost 9
.venv/bin/python -m pytest -q
```

Para las pruebas: `.venv/bin/pip install pytest`. Funciona con Python 3.9 o más nuevo.

## Extraer hechos con IA (en local)

Necesita [Ollama](https://ollama.com) abierto con el modelo `qwen3:8b`. El manuscrito no sale del equipo.

```bash
.venv/bin/python extraer.py proponer ordaz.md --base ordaz.ghost
.venv/bin/python extraer.py aprobar ordaz.propuesta.ghost
.venv/bin/python ghostwriter.py revisar ordaz.propuesta.ghost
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
| `historia "título"` · `manuscrito "ordaz.md"` | Título y texto donde se buscan las citas |
| `personaje Marta [nace 1992-05-02]` | La fecha puede ser año, mes o día |
| `lugar Café [en Madrid]` | Un lugar puede estar dentro de otro |
| `viaje Madrid Lima 12h` | Duración mínima, en ambos sentidos |
| `secreto hermanos "descripción"` | Algo que se puede saber o ignorar |
| `sabe Luis hermanos` | Lo sabe desde el principio |
| `dato Marta "color de los ojos" "negros"` | Algo que no cambia solo, de un personaje, lugar u objeto |
| `relacion Marta "hermana de" Luis` | Relación; dentro de una escena, vale desde ella |

Entre escenas, `capitulo "título"` empieza un capítulo: las escenas que lo siguen son suyas hasta el siguiente.
Solo agrupa; las escenas anteriores al primero no tienen capítulo.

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
| `intencional lugar "es un sueño"` | Acepta un choque (`tiempo`, `edad`, `lugar`, `conocimiento`, `vida`, `dato`) |
| `pendiente "texto"` | Hueco de trama por resolver |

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

A un hilo o a un secreto se le puede añadir `abierto "sigue en el segundo libro"` para que no avise.
A `coge`, `usa`, `da`, `deja`, `muestra`, `vinculo` y `contradice`, `porque "motivo"`.

## Cómo decide

- Los hilos y el lector siguen el orden del libro. Los objetos, las heridas y las muertes, la cronología.
- Un muerto en una escena posterior es una contradicción. Lo demás de la trama son preguntas.
- El lector se entera de un secreto cuando alguien lo `descubre` o lo `revela`, salvo `lector ignora`.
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
