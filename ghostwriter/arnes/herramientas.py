"""Las herramientas del arnés, con la forma que entiende un modelo."""

from __future__ import annotations

P = {"type": "string", "description": "Nombre del proyecto: letras, números, - o _."}
E = {"type": "string", "description": "Número de la escena, como en el plan."}
GP = {"type": "string", "description": "Nombre del proyecto (letras, números, - o _), o de una saga: NOMBRE.saga."}
HERRAMIENTAS = [
    ("guia", "Lee esto primero: cómo se trabaja con el arnés y el lenguaje de Ghostwriter entero.", {}, []),
    (
        "nuevo",
        "Crea un proyecto vacío: la teoría (PROYECTO.ghost) y el texto (PROYECTO.md).",
        {"proyecto": P, "titulo": {"type": "string"}},
        ["proyecto", "titulo"],
    ),
    (
        "declarar",
        "Sustituye la teoría y el plan: fichas (personajes, lugares, secretos, hilos, objetos, reglas…), "
        "capítulos y escenas con sus «debe» (lo que cada escena tiene que contar). Las escenas se numeran solas "
        "en el orden del plan: para meter una en medio, dale cualquier nombre («4b»); para moverla, mueve su "
        "bloque. El texto va con su escena, y «renumeradas» dice qué número tiene ahora cada una. Si no se "
        "puede leer, no guarda nada y dice dónde está el error. Devuelve el estado del libro.",
        {"proyecto": P, "teoria": {"type": "string", "description": "El .ghost entero."}},
        ["proyecto", "teoria"],
    ),
    (
        "estado",
        "Cómo está todo al empezar una escena (quién está dónde, qué sabe cada uno, qué lleva, qué sabe el "
        "lector, qué hilos siguen abiertos, qué predicen las reglas), qué tiene que contar según el plan y cómo "
        "acaba la escena anterior. Llámalo antes de escribir cada escena.",
        {
            "proyecto": P,
            "escena": E,
            "cuando": {
                "type": "string",
                "description": "Solo para una escena que aún no dice cuándo pasa: el momento en "
                "que pasará (2024-11-22 20:00), para ver edades y saberes de entonces. Sin él, se supone justo "
                "después de la última escena escrita.",
            },
        },
        ["proyecto", "escena"],
    ),
    (
        "escribir",
        "Pone el texto de una escena, con sus anotaciones [[hecho]] pegadas a la frase que lo prueba y líneas "
        ":: hecho. Contesta si el libro compila, los avisos de esta escena, qué del plan cumple, pistas de "
        "lo que falta anotar y lo que estorba en la prosa («estilo»: repeticiones, frases hechas, ritmo…). "
        "Prosa vacía quita el texto. «ensayo» solo comprueba, sin guardar.",
        {"proyecto": P, "escena": E, "prosa": {"type": "string"}, "ensayo": {"type": "boolean"}},
        ["proyecto", "escena", "prosa"],
    ),
    (
        "comprobar",
        "El estado del libro entero: si compila (sin contradicciones ni huecos), si está completo (además, "
        "sin nada pendiente), los avisos, lo pendiente, las palabras de cada escena y la revisión. "
        "«terminado» exige además todas las escenas escritas, revisadas y sin hallazgos abiertos.",
        {"proyecto": P},
        ["proyecto"],
    ),
    (
        "revisar",
        "Con «escena»: pasa por ella el auditor (¿cuenta el texto lo que dicen sus anotaciones? ¿cuenta algo que "
        "nadie anotó?) y el crítico (lo que un editor marcaría), con un modelo local distinto del que escribe. "
        "Tarda alrededor de un minuto. Sin «escena»: lo abierto del libro entero, sin IA. Cada hallazgo lleva "
        "un id y una cita literal; se cierra reescribiendo o con «descartar».",
        {"proyecto": P, "escena": E, "ia": {"type": "boolean", "description": "false: solo estilo, sin IA."}},
        ["proyecto"],
    ),
    (
        "descartar",
        "Cierra un hallazgo que no se va a arreglar, con el motivo (queda escrito). Úsalo cuando el hallazgo "
        "se equivoca o es una decisión de estilo, no para quitarse trabajo.",
        {"proyecto": P, "id": {"type": "string"}, "motivo": {"type": "string"}},
        ["proyecto", "id", "motivo"],
    ),
    (
        "leer",
        "El texto de una escena, o del libro entero si no se da escena. Sin anotaciones, salvo «anotado».",
        {"proyecto": P, "escena": E, "anotado": {"type": "boolean"}},
        ["proyecto"],
    ),
    (
        "teoria",
        "La teoría y el plan actuales (el .ghost), para cambiarlos con «declarar».",
        {"proyecto": P},
        ["proyecto"],
    ),
    ("deshacer", "Deshace el último «declarar» o «escribir».", {"proyecto": P}, ["proyecto"]),
    (
        "grafo",
        "Mira la historia como un grafo de grafos, sin cambiar nada: la historia entera (sus capas: estructura, "
        "tiempo, lugares, personajes, objetos, quién sabe qué, trama), una capa («capa:tiempo»), una escena "
        "(«escena:8»), un capítulo, o la ficha de cualquier cosa («personaje:Clara», «objeto:llave», "
        "«secreto:venta», «hilo:…», «lugar:…»): en qué escenas sale, con quién y qué cambia. Cada enlace lleva "
        "entre corchetes el identificador que se puede pedir después. En una saga (proyecto NOMBRE.saga), "
        "también «libro:2», y las escenas llevan su libro: «escena:L2-3».",
        {
            "proyecto": GP,
            "ver": {
                "type": "string",
                "description": "Qué mirar: historia (por defecto), capa:…, escena:…, capitulo:…, o tipo:nombre.",
            },
            "desde": {"type": "string", "description": "Solo lo que puede pasar desde esta fecha (AAAA, AAAA-MM…)."},
            "hasta": {"type": "string", "description": "Solo lo que puede pasar hasta esta fecha."},
        },
        ["proyecto"],
    ),
    (
        "buscar",
        "Encuentra el identificador de un personaje, lugar, objeto, secreto, hilo o escena por su nombre.",
        {"proyecto": GP, "que": {"type": "string"}},
        ["proyecto", "que"],
    ),
    (
        "impacto",
        "Si cambia esto, qué hay que releer: las escenas que dependen de una escena o de una ficha (quién "
        "vuelve a salir tras una muerte, quién lleva después un objeto, qué sabe alguien a partir de ahí, qué "
        "ordena una regla…), con el motivo de cada una. En una saga, también en los otros libros.",
        {"proyecto": GP, "que": {"type": "string", "description": "escena:8, personaje:Julia, objeto:llave…"}},
        ["proyecto", "que"],
    ),
    (
        "cambios",
        "Qué cambió desde la última versión guardada (o desde «version»): hechos nuevos o quitados, qué "
        "escenas releer por ello y qué contradicciones aparecen o se arreglan.",
        {"proyecto": P, "version": {"type": "string", "description": "Opcional: la versión con la que comparar."}},
        ["proyecto"],
    ),
    (
        "saga",
        "Una saga (varias historias como libros de una obra): sus libros y lo que no encaja entre ellos (alguien "
        "que muere en un libro y sale en otro, un objeto que cambia de manos sin explicación, lo que un libro da "
        "por sabido al empezar y no es así).",
        {"saga": {"type": "string", "description": "El nombre de la saga, con o sin .saga."}},
        ["saga"],
    ),
]
