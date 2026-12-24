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
| Ensayo o informe | secciones | fuentes, notas, ideas | que cada cita y cada dato tengan su fuente | hecho |
| Poema | poemas | su forma | que cada verso mida y rime como pide su forma | hecho |
| Contrato | cláusulas | partes, plazos, importes | que todo esté definido y cuadre | el siguiente |
| Manual | pasos | piezas, requisitos | que nada se use antes de tenerlo | después |

En el ensayo, la IA solo puede citar documentos que le das tú: un modelo local se inventa las fuentes si le dejas. Por eso no
copia las frases, las elige por su número, y el programa pone el texto del documento.

En el poema pasa algo parecido: un modelo así no sabe contar sílabas. Propone muchos versos, el programa mide y tira, y entre
los que quedan el modelo elige. La forma la decides tú: si no dices ninguna, verso libre.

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

escena 1 "Cuánta agua se pierde"
  debe sostiene fugas
```

| Línea | Significado |
|---|---|
| `fuente NOMBRE "documento" ["cómo se cita"]` | Un documento tuyo, junto al ensayo |
| `nota NOMBRE de FUENTE "frase"` | Una frase copiada de él. Tiene que estar tal cual |
| `tesis "…"` | Lo que el ensayo defiende |
| `idea NOMBRE "…" con NOTA, NOTA` | Una idea y las notas en que se apoya. Con `propia`, la dices tú |

En el texto, `[[cita informe-1]]` detrás de lo que esa nota respalda, y `[[propio]]` detrás de lo que dices tú. Al citar una
nota de una idea, la sección ya la sostiene; si es una idea propia, dilo con `:: sostiene prudencia`.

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

## De lo general a lo particular

Cada clase de texto cuelga de otra y hereda lo suyo: un soneto es un poema, y un poema es literario. Lo que comparten clases que no
son parientes (narrar, citar, versificar) son *capacidades*, y cada una usa las que necesita.

```bash
.venv/bin/python -m ghostwriter genero
.venv/bin/python -m ghostwriter genero soneto --pide versos=20
```

La primera enseña el árbol. La segunda, con qué se escribe un soneto y de dónde sale cada cosa; como además pide lo que un soneto no
puede ser, dice el choque y qué se puede hacer. De momento esto solo se mira: en un `.ghost` se sigue poniendo `genero novela`,
`ensayo` o `poema`.

## Cómo está hecho

- **[catalogo](ghostwriter/catalogo/__init__.py)**: el árbol está en [arbol.py](ghostwriter/catalogo/arbol.py), y quien calcula lo que
  hereda cada clase, en [configuracion.py](ghostwriter/catalogo/configuracion.py). El evaluador, Lean y Markov no lo usan.
- **[generos.py](ghostwriter/lenguaje/generos.py)**: los géneros que ya se saben escribir. Cómo se llaman sus partes sale de su clase, y
  las órdenes del lenguaje que admiten, de sus capacidades. Una historia dice el suyo en su primera línea, `genero novela`; sin ella, es una novela.
- **[oficios.py](ghostwriter/escritor/oficios.py)**: cómo planea y redacta la IA cada género. El de la novela está en
  [escritor/novela](ghostwriter/escritor/novela/__init__.py).
- **[oficio.py](ghostwriter/escritor/oficio.py)**: lo que tiene que saber hacer un oficio. El del ensayo está en
  [escritor/ensayo](ghostwriter/escritor/ensayo/__init__.py).
- **[fuentes](ghostwriter/fuentes/__init__.py)**: leer los documentos, comprobar las citas y los datos, y poner las notas al pie.
- **[verso](ghostwriter/verso/__init__.py)**: sílabas, rimas y formas; no sabe nada de Ghostwriter. Quien mira un poema con ello es
  [metrica.py](ghostwriter/textos/metrica.py), y quien lo escribe, [escritor/poema](ghostwriter/escritor/poema/__init__.py).
- **[avisos.py](ghostwriter/textos/avisos.py)**: lo que no cuadra en el texto de cada género, junto. Aquí se enchufa la comprobación
  de uno nuevo, y con eso ya sale en el editor, en la lista de avisos, en la terminal y en el arnés.
- **[genero.js](ghostwriter/web/estatico/js/base/genero.js)**: los nombres en la pantalla. En la página, lo que solo es de algunos
  géneros lleva `data-solo="novela ensayo"`; en el código, lo que cambia de uno a otro es una tabla que se lee con
  `segunGenero`. Qué pestañas enseña cada uno está en [pantalla.js](ghostwriter/web/estatico/js/base/pantalla.js).
- **[por_pasos.py](ghostwriter/escritor/por_pasos.py)**: las paradas y las aprobaciones, iguales para todos.
- El núcleo no sabe de géneros. Comprueba lo que se le dice: donde no hay personajes, no hay edades que revisar.

Por dentro, una parte se llama siempre «escena» y un grupo de partes, «capítulo», sean lo que sean para quien escribe.

[test_generos.py](pruebas/test_generos.py) recorre el camino entero con un género de mentira, una receta sin personajes
ni lugares. Si algo de lo común vuelve a dar por hecho que el texto es una novela, esa prueba falla.

## Lo que falta para el siguiente

- Un contrato no argumenta ni cuenta una historia: necesita sus fichas (partes, plazos, importes) y su comprobación.
- Lo demás ya tiene su sitio: su `Clase`, su `Genero`, su `Oficio`, su comprobación en `avisos.py` y su entrada en las tablas de la página.
