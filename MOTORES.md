# Los tres motores

Ghostwriter mira una novela de tres maneras, y nunca las mezcla:

| Motor | Pregunta | Lo que dice es… | Está en |
|---|---|---|---|
| **Evaluador** | ¿Cabe esta idea? ¿Qué le falta? | Un juicio, con sus razones y pruebas | `ghostwriter/evaluador` |
| **Validador formal** (Lean 4) | ¿Puede ser verdad todo esto a la vez? | Una demostración, o «sin comprobar» | `lean/` y `ghostwriter/formal` |
| **Predictivo** (Markov) | ¿Qué suele venir ahora? ¿Suena a este libro? | Una costumbre con su probabilidad | `ghostwriter/markov` |

Los tres leen la misma historia y ninguno sabe cómo es otro por dentro: se hablan con mensajes JSON con versión. En la app
están en la pestaña **Evaluar**; en la terminal, cada uno tiene su orden. Nada sale de tu equipo.

## Qué había y qué se ha añadido

El diagnóstico, sacado del código que ya existía:

1. **Del evaluador** existían las piezas sueltas: el núcleo con Z3, el auditor, el crítico y la segunda opinión con el modelo
   local, las comprobaciones de estilo y los caminos posibles ya ensayados. Faltaba quien las juntara: entender una idea en
   lenguaje corriente, un veredicto con su motivo, guardar cada evaluación, seguir una que se corta y comparar versiones.
2. **Se ha reutilizado** todo eso, y además el lenguaje `.ghost`, el grafo, las versiones con git y las citas como prueba.
   No se ha reescrito nada que funcionara.
3. **Para Lean** hacía falta todo: los tipos, las reglas, sus demostraciones, el programa y el mensaje que lo une con el núcleo.
4. **Para Markov** también: no había ningún modelo estadístico, solo consecuencias lógicas de tus reglas.
5. **El modelo común** es el grafo que ya había, con identificadores que no cambian al renombrar o mover, la certeza de cada
   dato y su historial. Lean y Markov reciben lo que necesitan de él.
6. **Lo mínimo para unirlos** era poder ensayar una escena sin guardarla y dar a cada motor un contrato. De ahí salió lo demás.

## Cómo se evalúa una idea

«En el siguiente capítulo, María regresa a la casa de su hermano» pasa por ocho etapas. Cada una se guarda al acabar: si se
corta, sigue por donde iba.

| Etapa | Qué hace |
|---|---|
| 1. Entrada | Reconoce a quién nombra («su hermano» es Luis), dónde y detrás de qué escena, y busca lo que ya consta |
| 2. Descomposición | La convierte en hechos `.ghost`. Los que se deducen llevan `#?`; los que tú confirmas, no |
| 3. Análisis | Ensaya la escena con el núcleo, busca lo que falta o se repite y, si hay modelo local, le pide preguntas y críticas |
| 4. Contraste | Junta lo repetido y descarta lo que no se sostiene: una crítica sin cita real no pasa |
| 5. Validación formal | Se lo pregunta a Lean |
| 6. Predicción | Se lo pregunta a Markov, y prueba con el núcleo cada alternativa antes de proponerla |
| 7. Veredicto | Una tabla de reglas, siempre en el mismo orden ([veredicto.py](ghostwriter/evaluador/veredicto.py)) |
| 8. Informe | Conclusión, pruebas, desacuerdos entre motores y otras posibilidades |

| Resultado | En la app | Cuándo |
|---|---|---|
| `ACCEPTED` | Adelante | No contradice nada |
| `ACCEPTED_WITH_WARNINGS` | Adelante, con avisos | Hay cosas menores que mirar |
| `REQUIRES_REVISION` | Hay que revisarla | Contradice algo que tiene arreglo, o le falta algo que tenía que cumplir |
| `REJECTED` | No cabe en la historia | Contradice hechos confirmados y no cabe en ningún otro punto del libro |
| `INSUFFICIENT_DATA` | Faltan datos | No se sabe de quién o de qué habla |

Cada hallazgo es de una de tres clases, y no se confunden: **lo que se puede comprobar**, **criterio de editor** y **riesgos y
costumbres**. Los dos últimos nunca suspenden una idea. Una contradicción pesa siempre, por muy habitual que sea el paso. Y la
última palabra es tuya: puedes llevar a la novela una idea rechazada.

## El validador formal

[Garantias.lean](lean/Ghostwriter/Garantias.lean) demuestra que, si el validador no encuentra fallos, entonces es verdad que nadie
aparece después de morir, nadie muere dos veces, los padres nacen al menos diez años antes que sus hijos, nadie es su propio
abuelo, las escenas respetan su orden y **se cumplen tus leyes**, las que escribes con `ley`. Son teoremas sobre el programa que
se ejecuta, no sobre un ejemplo. También comprueba viajes, edades, días de la semana y quién sabe qué.

Para una contradicción hace falta lo contrario: probar que ninguna cronología sirve. Lean lo comprueba con un certificado, y por
eso el informe puede decir «demostrado con Lean». Si se rinde antes de encontrarlo, no lo dice.

Cada hecho lleva su certeza: `CONFIRMED` (lo escribiste o lo aprobaste), `INFERRED` (`#?`), `UNCERTAIN` (`#??`) o `UNRESOLVED`.
Lo que solo se deduce nunca da una contradicción segura: da un aviso «si lo he entendido bien».

**Instalarlo.** No hay que hacer nada: viene compilado en `lean/bin` (22 MB entre todos) y Ghostwriter usa el de tu equipo.

| Equipo | Qué necesita |
|---|---|
| Mac, con chip de Apple o de Intel | macOS 15 o posterior |
| Linux de 64 bits, x86 o ARM | glibc 2.17 o posterior, que es lo normal; en Alpine no va |
| Windows de 64 bits | probado en Windows Server 2025 |

Los compila y los prueba GitHub en una máquina de cada tipo, con [validador.yml](.github/workflows/validador.yml).

En un Mac no lleva firma de Apple, así que si bajas Ghostwriter con el navegador, macOS lo retiene; el instalador te pregunta si
lo permites. Si lo bajas con `git clone`, no lo retiene.

En cualquier otro equipo se compila una vez con Lean 4.37.1 (unos 650 MB de descarga, de
[leanprover/lean4](https://github.com/leanprover/lean4/releases)):

```bash
cd lean && lake build
```

También vale otro programa, si `GHOSTWRITER_LEAN` dice dónde está. Sin ninguno todo funciona: las contradicciones las sigue
buscando el núcleo con Z3, y el informe dice «sin comprobar» en vez de callárselo.

## El motor predictivo

Son cadenas de Markov de varios órdenes, con suavizado y con vuelta a contextos más cortos cuando el largo no se ha visto:

| Nivel | Qué encadena |
|---|---|
| Palabras | Qué palabra sigue a otras |
| Construcción | Qué clase de palabra sigue a otra |
| Acciones | Qué hace alguien después de hacer otra cosa: «dobló la carta», «no miró atrás» |
| Hechos | Qué paso de la trama sigue a otro: se abre un hilo, se cuenta un secreto, alguien muere |
| Discurso | Cómo se alternan acción, descripción, diálogo y pensamiento, y cómo es cada escena |
| Estilo | El perfil de un texto frente a otro: largo de las frases, puntuación, vocabulario |

Aprende de tus historias al evaluarlas, y solo relee las escenas que han cambiado. Un libro de una saga aprende también de los
demás. Hay un modelo por saga, por obra, por narrador y por personaje. Con `aprender` le das textos de referencia, y con `aprender … --olvidar` los olvida. De todo lo que lee guarda una copia
comprimida en tu equipo, para no proponerte frases que ya existen. Con la misma semilla contesta siempre lo mismo.

Las frases salen de dos maneras. La mayoría encadena acciones enteras que el libro ya ha contado de alguien, y a veces se las da
a otro personaje de la escena: «Mateo dobló la carta y se levantó sin contestar» ([oraciones.py](ghostwriter/markov/oraciones.py)).
Lo que solo vale para una persona («se quedó quieta», «miró a su padre») no cambia de dueño. Las demás van palabra a palabra, y
solo salen si cada una se ha leído detrás de las de antes, si hay un verbo por oración y si concuerdan. Con Ollama abierto, el modelo local relee cada una y descarta las que cuentan algo imposible ([repaso.py](ghostwriter/evaluador/repaso.py)); no
escribe ni cambia ninguna. Si no queda ninguna buena, no se enseña nada.

## En la terminal

```bash
.venv/bin/python -m ghostwriter evaluar valdemora.ghost "Vidal devuelve la maquinaria" --escena 18
.venv/bin/python -m ghostwriter validar valdemora.ghost
.venv/bin/python -m ghostwriter predecir valdemora.ghost --escena 15
.venv/bin/python -m ghostwriter estilo valdemora.ghost 9
.venv/bin/python -m ghostwriter continuar valdemora.ghost "Clara abrió la puerta del"
.venv/bin/python -m ghostwriter variar valdemora.ghost "Clara subió despacio la escalera."
.venv/bin/python -m ghostwriter comparar valdemora.ghost otra.ghost
.venv/bin/python -m ghostwriter aprender un-libro.txt
```

`evaluar` sin idea mira una escena (`--escena`) o la obra entera. Con `--json` sale el mensaje completo. `evaluar` y `validar`
acaban con error (1) si hay algo que resolver, para usarlos en un guion.

## Los contratos

Están en [esquemas](ghostwriter/contratos/esquemas/), con su versión en el nombre. Cada mensaje se comprueba al salir y al llegar.

| Contrato | De quién a quién |
|---|---|
| `modelo-narrativo` | El grafo de la historia, para quien lo quiera leer |
| `estado-formal` → `dictamen-formal` | Lo que se pregunta a Lean y lo que contesta |
| `peticion-prediccion` → `prediccion` | Lo mismo, con Markov |
| `evaluacion` | El informe |

Las evaluaciones, lo aprendido y el historial del grafo se guardan en `.ghostwriter/motores.sqlite`, junto a tus historias. Si lo
borras pierdes eso, nunca la novela.

## Lo que no hacen

- **Lean no sabe si algo está bien escrito.** Eso no se puede demostrar, y fingirlo sería engañarte. Cada dictamen dice qué ha
  quedado sin mirar.
- **Markov no entiende la historia.** Sus pasos de trama se prueban con el núcleo antes de enseñarlos. Sus frases son sueltas: se
  leen bien, pero no saben qué ha pasado, y repiten acciones que ya están en tu libro. Con un libro corto en el que casi nadie
  hace nada (mucha descripción, mucho recuerdo) salen pocas.
- **Lo que se aparta del estilo no es un error**, y así se dice.
- **Sin modelo local, la idea se lee por los nombres**: reconoce personajes, lugares, muertes y secretos, y poco más. Con él
  entiende mejor, y también se equivoca. Si duda de quién está en la escena o de dónde pasa, te lo pregunta, y siempre puedes
  corregir los hechos antes de fiarte del resultado. Lo que en la idea solo se teme, se promete, se finge o se cuenta no se toma
  por hecho ([suposiciones.py](ghostwriter/evaluador/suposiciones.py)). De «Si Teresa muriera, Irene no volvería» no saca nada:
  te pregunta qué pasa de verdad.
- **Nadie valora si una idea es buena.** Dice si cabe, qué deja sin resolver y si es previsible.
