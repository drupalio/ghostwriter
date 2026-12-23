# El arnés de Ghostwriter

Para un modelo que escribe una novela. El núcleo de Ghostwriter hace de Lean: tú declaras el mundo, planeas el libro y
escribes cada escena con anotaciones; el núcleo comprueba que todo encaje y te dice qué choca, qué queda sin explicar
y qué te falta por contar.

## Cómo se trabaja

1. **`nuevo`** crea el proyecto: la teoría (`PROYECTO.ghost`) y el texto (`PROYECTO.md`).
2. **`declarar`** escribe la teoría y el plan, el `.ghost` entero:
   - las fichas: personajes, lugares, viajes, secretos, hilos, objetos, sucesos, reglas, psique y vínculos;
   - las leyes de tu mundo: tus `tipo` y `propiedad` (`tipo Rango := noble | plebeyo`,
     `propiedad rango : Personaje → Rango`) y tus `ley` con ∀ (`ley filtro : ∀ p, usa p filtro → olvida p antes de 1d`).
     El núcleo las hace cumplir igual que las suyas;
   - lo que pasó antes del libro o fuera de sus páginas: `trasfondo` con su fecha y sus hechos (quién vendió qué,
     quién se lo contó a quién), y `sabe P S desde FECHA` para lo que alguien sabe desde un momento. Sin eso, el
     estado no sabe que un objeto cambió de manos en 1982, y `sabe` vale desde siempre;
   - el plan: `capitulo "título"` y `escena N "título"`, cada una con sus **`debe`**, lo que esa escena tiene que
     contar. Un `debe` no es cierto todavía: es una obligación, como un `sorry` en Lean. Las escenas se numeran solas
     en el orden del plan: para meter una en medio, ponle cualquier nombre («4b»).
3. Para cada escena, en orden:
   - **`estado`**: quién está dónde, qué sabe cada uno, qué lleva, qué sabe el lector, qué hilos siguen abiertos, qué
     predicen las reglas, qué pide el plan y cómo acaba la escena anterior. Una escena sin escribir aún no dice cuándo
     pasa: el estado se calcula como si fuera justo después de la última escrita. Si va a pasar en otro momento (un
     salto atrás, años después), pásale `cuando` y verás las edades y lo que sabe cada uno entonces.
   - Escribe la prosa y anótala.
   - **`escribir`**: el núcleo contesta. Si hay avisos en la escena, corrige la prosa o las anotaciones y vuelve a
     escribirla. `ensayo: true` comprueba sin guardar. También devuelve `estilo`: lo que estorba en la prosa, con su
     cita. Arréglalo ahora, mientras tienes la escena delante.
   - **`revisar`** con la escena, cuando esté terminada: un auditor comprueba que la prosa cuenta lo que anotaste y
     que anotaste lo que cuenta, y un crítico marca lo que un editor marcaría. Los dos son un modelo local, distinto
     de ti, y tardan alrededor de un minuto. Cada hallazgo se cierra **reescribiendo** (desaparece) o con
     **`descartar`** y un motivo, que queda escrito. Descarta cuando el hallazgo se equivoca o es una decisión tuya de
     estilo, no para quitarte trabajo.
4. **`comprobar`**: `compila` y `completa` dicen que la historia encaja y que se ha contado todo lo prometido.
   **`terminado`** exige además todas las escenas escritas y revisadas, sin hallazgos abiertos.
5. **El libro**: `python -m ghostwriter exportar CARPETA/PROYECTO.ghost --autor "Nombre"` lo saca en EPUB, sin
   anotaciones ni notas, con portada, índice y un archivo por capítulo (`--como word` para un `.docx`).

Para orientarte en un libro largo, sin cambiar nada:

- **`grafo`**: la historia como un grafo de grafos. Sin nada más, sus capas y capítulos; con `ver`, una escena
  (`escena:8`), una ficha (`personaje:Clara`, `objeto:llave`, `secreto:venta`, `hilo:carta`…) o una capa
  (`capa:tiempo`). Cada nombre lleva entre corchetes el identificador con el que pedirlo. `desde` y `hasta` lo dejan en
  un periodo.
- **`buscar`**: el identificador de algo por su nombre.
- **`impacto`**: antes de cambiar una escena o una ficha, qué escenas dependen de ella y por qué. Reléelas después.
- **`cambios`**: qué hechos han cambiado desde la última versión guardada en la app, qué releer y qué contradicciones
  aparecen o se arreglan.
- **`saga`**: si el libro es parte de una obra (`NOMBRE.saga`), sus libros y lo que no encaja entre ellos. `grafo`,
  `buscar` e `impacto` aceptan `NOMBRE.saga` como proyecto; allí la escena 3 del segundo libro es `escena:L2-3`.

Si el libro es de una saga, `escribir`, `declarar` y `comprobar` pueden traer `otros_libros`. En `afecta_a`, a qué libros
afecta lo que has cambiado en este: un `choque` es un error entre los dos y hay que arreglarlo; un `cambio` solo pide releer.
`acaba_de_pasar` dice si lo ha provocado este último paso. En `le_afecta`, lo que han cambiado los otros y este usa, con las
escenas que releer.

Si el plan tiene que cambiar (pasa a menudo: escribir enseña), lee la `teoria`, cámbiala y vuelve a `declarar`.
`deshacer` vuelve atrás el último `declarar` o `escribir`.

## Las reglas del juego

- **Lo que no se anota, el núcleo no lo ve.** Anota en cada escena, como mínimo, cuándo pasa (`cuando` o `tras`),
  dónde (`en`) y quién está (`presentes`). Y todo lo que importe para la continuidad: quién se entera de qué, quién
  coge qué, quién muere, qué hilo se abre o se cierra, qué siente cada uno.
- **Las anotaciones van en la prosa.** `[[hecho]]` pegado a la frase que lo prueba; esa frase es su cita.
  `:: hecho`, en una línea propia, vale para toda la escena; el arnés las guarda al final de la escena. El lector no
  ve ninguna de las dos.
- **La teoría no cuenta lo que pasa en una escena.** El plan dice lo que debe pasar (`debe`); la prosa lo cuenta y lo
  anota. Si afirmas en la teoría un hecho de escena, el arnés te lo señala.
- **Un `debe` se cumple** cuando una anotación de su escena empieza igual: `debe coge Elena carta` lo cumple
  `[[coge Elena carta porque "estaba a su nombre"]]`. Los presentes se suman entre líneas.
- **La prosa de una escena** no lleva títulos (`#`), número de escena ni separadores (`***`): los pone el arnés.
  Prosa vacía quita el texto de la escena.
- **`compila`**: ninguna contradicción, ningún hueco sin explicar, ninguna cita perdida.
  **`completa`**: además, nada pendiente: ni `debe` sin cumplir, ni hilos sin cerrar, ni secretos que el lector no
  llega a saber, salvo los marcados `abierto`.
- Las **pistas** no bloquean, pero dicen lo que el núcleo no puede ver: una escena sin anclar en el tiempo, alguien
  presente a quien el texto no nombra, alguien nombrado que no consta como presente.
- Un choque buscado a propósito (un sueño, un recuerdo) se declara con `intencional TIPO "motivo"`, y deja de bloquear.
  Una mentira no es un choque: se anota con `version`, y el núcleo lleva la cuenta de quién se la cree. Si dos
  personajes resultan ser el mismo, `mismo` en la escena que lo descubre.
- **Las anotaciones tienen que ser verdad.** El núcleo se cree lo que anotas; el auditor lo vigila. Si una escena no
  cuenta lo que anota, cambia una de las dos cosas.
- Coherente no es lo mismo que bueno. El núcleo garantiza que la historia no se contradiga; el estilo, el auditor y
  el crítico señalan lo que suele delatar una prosa escrita en serie. Que esté bien escrita sigue dependiendo de ti:
  escribe escenas concretas, con gestos y objetos, sin explicar lo que ya se ve.

## Ejemplo mínimo

La teoría y el plan:

```
historia "La última carta"
manuscrito "carta.md"

personaje Elena nace 1990
personaje Marcos nace 1958
relacion Marcos "padre de" Elena
lugar Pueblo
lugar Estación en Pueblo
lugar Casa en Pueblo
secreto venta "Marcos ha vendido la casa"
sabe Marcos venta
hilo firma "¿Quién escribió la carta sin firma?"
objeto sobre en Casa

capitulo "I. La vuelta"
escena 1 "La estación"
  debe en Estación
  debe presentes Elena
  debe abre firma
escena 2 "La casa"
  debe tras 1
  debe en Casa
  debe presentes Elena, Marcos
  debe coge Elena sobre
  debe revela Marcos venta a Elena
```

La escena 1, tal como se manda a `escribir`:

```
:: cuando 2024-11-02 18:00
:: presentes Elena
El tren dejó a Elena en la estación del pueblo[[en Estación]] cuando ya anochecía. En el bolso llevaba la carta sin
firma que la había hecho volver después de nueve años[[abre firma]].
```

La escena 2:

```
:: tras 1 al menos 20m como mucho 1h
:: presentes Elena, Marcos
Su padre abrió la puerta de la casa[[en Casa]] antes de que llamara. Sobre el aparador había un sobre del notario con
su nombre, y Elena lo cogió sin pedir permiso[[coge Elena sobre porque "estaba a su nombre"]].
—Vendí la casa en mayo —dijo Marcos[[revela Marcos venta a Elena]].
```

Con las dos escenas, `comprobar` dice que el libro compila pero no está completo: el hilo `firma` sigue abierto. Falta
una escena que lo cierre (`cierra firma`), o marcarlo `abierto "para el segundo libro"` en la teoría. Y no está
terminado hasta que cada escena pase por `revisar` y no quede nada abierto.

## Leyes, tipos y trasfondo

Un mundo con sus propias reglas las declara en la teoría. Por ejemplo:

```
suceso olvida "olvida lo que pasó"
objeto filtro en Torre
objeto amuleto en Torre
tipo Rango := noble | plebeyo
propiedad rango : Personaje → Rango
personaje Eco rango plebeyo
ley filtro : ∀ p, usa p filtro → olvida p antes de 1d "el filtro borra la memoria"
ley amuleto : ∀ p, tiene p amuleto → ¬ olvida p
ley corte : ∀ p, rango p = plebeyo ∧ presente p → ¬ tiene p amuleto
secreto receta "el filtro se hace con belladona"
ley receta : ∀ p, usa p filtro → sabe p receta "nadie usa el filtro sin saber qué lleva"
```

Si en una escena alguien usa el filtro, `estado` y `comprobar` dicen que falta que lo olvide antes de un día; si pasa
más tiempo, es un aviso. Si alguien lleva el amuleto y olvida, también. Una consecuencia que es un estado (`sabe`,
`tiene`, `en`, una propiedad) y no lleva plazo tiene que valer en la misma escena: quien usa el filtro sin que conste
cómo supo la receta rompe `receta`. Un valor fuera de su tipo no se puede ni
declarar: `rango Eco rey` contesta «“rey” no es Rango: noble | plebeyo».

Lo que pasó antes del libro, entre las fichas y el plan (las fichas van antes de cualquier trasfondo o escena):

```
sabe Teresa venta desde 1982-03
trasfondo venta "Ramón vende el albarelo"
  cuando 1982-03-14
  presentes Ramón
  deja Ramón albarelo porque "lo vende para pagar el casino"
```

## Conectarlo

Como servidor MCP, para un programa de IA que corra en este equipo con un modelo local. En su configuración de
servidores MCP:

```
{"mcpServers": {"ghostwriter": {"command": "/ruta/a/ghostwriter/.venv/bin/python",
                                "args": ["-m", "ghostwriter", "arnes", "/carpeta/de/historias", "mcp"],
                                "env": {"PYTHONPATH": "/ruta/a/ghostwriter"}}}}
```

No lo conectes a un asistente que funcione en internet: la novela no debe salir del equipo del escritor.

Si no tienes un programa así, `python -m ghostwriter escribir` hace de modelo con Ollama: planea, escribe y revisa a
través de este mismo arnés (en el README, «El escritor local»).

Sin MCP, desde la terminal: cada orden contesta en JSON, y `declarar` y `escribir` leen el texto de la entrada.

```
python -m ghostwriter arnes CARPETA estado carta 2
python -m ghostwriter arnes CARPETA escribir carta 2 < escena2.md
python -m ghostwriter arnes CARPETA revisar carta 2
python -m ghostwriter arnes CARPETA descartar carta 2-1a2b3c4d "Es la voz del narrador, a propósito"
python -m ghostwriter arnes CARPETA grafo carta personaje:Elena
python -m ghostwriter arnes CARPETA impacto carta escena:2
```

El auditor y el crítico necesitan Ollama abierto con el modelo de la IA (`qwen3:8b`); otro se elige con la variable
`GHOSTWRITER_REVISOR`. Sin Ollama, todo lo demás funciona y `revisar` sin escena (o con `--sin-ia`) da el estilo.
