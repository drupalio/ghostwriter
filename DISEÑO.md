# Ghostwriter como Lean: diseño

Propuesta para revisar antes de construir. La idea central: **el escritor escribe en el metalenguaje y el núcleo le
contesta mientras escribe**, como en Lean. La IA queda al margen y nada depende de ella.

## 1. Dos sitios donde escribir, un solo lenguaje

### En la prosa: las anotaciones van con la frase que las prueba

```markdown
## I. La vuelta

**1.** El tren regional dejó a Clara en la estación de Valdemora a las seis de la tarde del 3 de diciembre.
Tenía treinta y cuatro años[[edad Elena 34]] y llevaba nueve sin volver.
:: cuando 2025-11-14 17:00
:: en Puerto
:: presentes Elena, Julián
```

- `[[ … ]]` va pegado a una frase: **esa frase es la prueba**. Ya no hace falta copiar la cita.
- Una línea `:: …` vale para toda la escena.
- Al exportar a Word, las anotaciones desaparecen.

### En archivos aparte: la teoría de tu mundo

Lo que no pertenece a ninguna frase va en `.ghost`: personajes, lugares, tipos, relaciones y leyes. Es el equivalente
a las definiciones de Lean. Una historia puede usar varios archivos (`personajes.ghost`, `magia.ghost`…) y un
**preludio** común.

Los hechos de escena pueden ir en los dos sitios. El núcleo los junta.

## 2. Un lenguaje con tipos: nada de texto que el núcleo no entienda

Hoy `relacion Marta "hermana de" Luis` o `sufre Luis "brazo roto"` son cadenas: el núcleo no sabe qué significan.
En el lenguaje nuevo, todo lo que se escribe está declarado y tiene un tipo.

```ghost
-- tipos básicos que trae el núcleo: Personaje, Lugar, Objeto, Secreto, Escena, Momento, Duración, Número

tipo Color := negro | castaño | rubio | gris | azul | verde
tipo Herida := leve | grave | mortal

propiedad ojos : Personaje → Color              -- no cambia sola: hace falta un «cambia … porque»
estado herida : Personaje → Herida              -- puede cambiar con el tiempo

relacion madre_de : Personaje → Personaje
relacion hermano_de : Personaje → Personaje  simétrica

personaje Elena  nace 1991-02-11  ojos castaño
personaje Julián nace 1986-09-03  ojos gris
hermano_de Julián Elena
```

Escribir `ojos Elena verde` en la escena 9 ya no es «una palabra distinta»: es un valor distinto de un tipo cerrado,
y el núcleo sabe que choca.

## 3. Leyes que escribe el escritor, no yo en Python

Hoy reglas como «una madre es mayor que su hijo» o «un muerto no aparece» están programadas en Python. En el
lenguaje nuevo son **axiomas** escritos en Ghost. Los que valen para cualquier novela vienen en el preludio, que se
puede leer y cambiar:

```ghost
-- preludio.ghost
axioma madre_mayor : ∀ m h, madre_de m h → nace m + 12a ≤ nace h
axioma muertos_no_vuelven : ∀ p e, muere p en e → ∀ e2 después de e, p ∉ presentes e2
axioma un_sitio : ∀ p e, p ∈ presentes e → en p (lugar e) durante e
```

Y cada mundo añade los suyos:

```ghost
-- magia.ghost
suceso bebe : Personaje → Objeto
suceso olvida : Personaje
ley filtro : ∀ p, bebe p filtro → olvida p  antes de 1d
ley amuleto : ∀ p, tiene p amuleto → ¬ olvida p
```

El núcleo comprueba con Z3 que **existe al menos una historia** que cumple todos los axiomas, leyes y hechos. Los `∀`
recorren conjuntos finitos (tus personajes y tus escenas), así que siempre tiene respuesta. Si no existe ninguna, te
muestra el menor conjunto de líneas que chocan entre sí, cada una con su frase.

`intencional` y `porque` siguen funcionando: desactivan una ley en un punto concreto, y queda escrito por qué.

## 4. El editor: comprobación en vivo y panel de estado

Lo que Lean llama *infoview*:

```
┌─ texto con anotaciones ─────────────────┬─ estado en el cursor ───────────────┐
│ **9.** El viernes por la noche, Elena   │ Escena 9 · 2025-11-21 21:00 · Faro   │
│ subió sola al faro[[en Faro]]. Le había   │                                      │
│ jurado a su padre que nunca entraría… │ Elena  34 años · tiene llave         │
│ Sus ojos verdes[[ojos Elena = verde]]      │        sabe: venta                   │
│                 ~~~~~~~~~~~~~~~~~~       │ Rosa   muerta (escena 6)             │
│  ✗ Elena tiene los ojos castaños         │                                      │
│    (personajes.ghost, línea 12)          │ Por demostrar                        │
│                                          │  · hilo testamento: abierto (esc. 4) │
│                                          │  · regla temporal → corte: espera    │
└──────────────────────────────────────────┴──────────────────────────────────────┘
```

- Comprueba al dejar de teclear, en menos de medio segundo. Los errores se subrayan en su línea y la explicación sale
  en el margen.
- **Estado en el cursor**: quién está, dónde, qué sabe, qué lleva y qué siente en ese punto exacto del libro.
- **Por demostrar**: lo que la historia debe y aún no ha pagado, como hilos abiertos, reglas que esperan su efecto o
  secretos que el lector necesita. Son los *goals* de Lean.
- Autocompletado de nombres y valores: solo puedes escribir lo declarado.
- «Ir a la definición»: de `Elena` a su ficha, y de una ley a su archivo.

Las vistas Mapa, Personajes, Trama y Reglas siguen, pero se leen de lo que escribes. Dejan de ser el sitio donde se
edita.

## 5. La IA, al margen

- **Sin Ollama, todo funciona.** El núcleo y el editor no la usan.
- En el editor, la IA puede **sugerir una anotación** para la frase en la que estás, en gris, y la aceptas con Tab.
  Lo que acepta lo comprueba el núcleo como si lo hubieras escrito tú.
- «Leer manuscrito con IA», «¿Qué podría pasar?» y las búsquedas pasan a un menú «Asistente». Siguen disponibles,
  pero ya no son la forma principal de trabajar.

## 6. Qué se aprovecha y qué cambia

| Se aprovecha | Cambia |
|---|---|
| El núcleo con Z3: cronología, edades, viajes, saberes | Los tipos y los axiomas pasan a ser parte del lenguaje |
| Las citas como prueba (ahora implícitas con `[[ ]]`) | Las reglas de Python pasan al preludio en Ghost |
| Escenas, capítulos, Word, exportar, Deshacer | El editor de texto pasa a ser la vista principal |
| Las historias `.ghost` de ahora | Se leen igual; el texto libre se convierte en tipos al abrirlas |

## 7. Fases

1. **Hecha.** **Editor en vivo con anotaciones en la prosa** (`[[ ]]` y `::`), con el lenguaje de hoy. Subrayado de errores,
   estado en el cursor y «por demostrar». Es el cambio que más se nota.
2. **Hecha en parte.** **Tipos, propiedades y relaciones declaradas**, con el preludio en Ghost. Lo que hoy es texto
   libre (relaciones, heridas, colores, emociones, psique) pasa a valores con tipo.
   Hecho: `tipo`, `propiedad` (no cambia sin `cambia … porque`) y `estado` (cambia con la historia), con el valor
   comprobado contra su tipo al leerlo y visible en el estado de cada escena. Falta: las reglas del núcleo siguen en
   Python (no hay preludio en Ghost), y relaciones, heridas, emociones y psique siguen siendo texto.
3. **Hecha en parte.** **Axiomas y leyes con `∀`**, escritos por el escritor y comprobados por Z3, con el choque mínimo
   explicado.
   Hecho: `ley` con `∀`, `∧`, `¬`, comparaciones y plazos (`antes de`, `durante`), probada con cada combinación de
   valores escena a escena, con `intencional ley`. Falta: no pasa por Z3 (se evalúa sobre la cronología que el núcleo
   ya ha resuelto, así que una ley no ayuda a fechar escenas), y el aviso nombra la escena y la ley, no el grupo
   mínimo de líneas que chocan.
4. **La IA al margen**: sugerencias en el editor y el menú «Asistente».

Cada fase termina con la app funcionando y con «Las horas de Valdemora» escrito de la forma nueva.

Además, fuera de las fases:

- **El arnés** ([arnes.py](arnes.py), [ARNES.md](ARNES.md)): las herramientas con que un modelo escribe un libro con el
  núcleo, el plan como especificación (`debe`), escenas que se insertan y mueven sin renumerar a mano, y
  `trasfondo` / `sabe … desde` para lo que pasó fuera de las páginas.
- **La revisión de la prosa**: estilo sin IA ([estilo.py](estilo.py)), y un auditor y un crítico con un modelo local
  ([revision.py](revision.py)). Lo que digan se cierra reescribiendo o descartando con motivo; un libro no está
  terminado hasta que no queda nada abierto.
