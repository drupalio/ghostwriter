"""Lo que se le pide al modelo que escribe un ensayo o un informe."""

from __future__ import annotations

import json

from ghostwriter.ia.esquemas import TXT, lista, obj
from ghostwriter.lenguaje import lectura

NUMEROS = lista({"type": "integer"})
ELEGIDAS = obj(frases=NUMEROS)
PLAN = obj(
    titulo=TXT,
    tesis=TXT,
    secciones=lista(obj(titulo=TXT, que_cuenta=TXT, ideas=lista(obj(idea=TXT, notas=NUMEROS)))),
)
EJEMPLO = {
    "titulo": "La biblioteca que nadie cierra",
    "tesis": "Abrir la biblioteca por la noche cuesta menos que mantener las salas de estudio de los barrios",
    "secciones": [
        {
            "titulo": "Quién estudia de noche",
            "que_cuenta": "Cuánta gente busca sitio cuando la biblioteca ya ha cerrado. Con eso se ve que el problema "
            "existe y a quién toca.",
            "ideas": [
                {"idea": "La mitad de los estudiantes no tiene dónde estudiar después de las nueve", "notas": [2]}
            ],
        },
        {
            "titulo": "Lo que cuesta cada cosa",
            "que_cuenta": "Compara el gasto de las salas con el de alargar el horario.",
            "ideas": [
                {"idea": "Las salas de barrio cuestan más por persona que el horario ampliado", "notas": [1, 4]},
                {"idea": "Conviene probarlo un curso antes de decidir", "notas": []},
            ],
        },
    ],
}
SUBRAYA = """Lees un trozo de un documento para preparar un ensayo sobre un tema. Sus frases van numeradas. Devuelve los
números de las que servirían de prueba en ese ensayo: datos, cifras, hechos, definiciones y conclusiones.
- Cada frase se citará sola: elige las que se entienden sin las demás.
- Fuera títulos, índices, saludos y frases que solo anuncian lo que viene.
- Como mucho {cuantas}, de la más útil a la menos. Si el trozo no tiene que ver con el tema, ninguna.
Devuelve JSON: {{"frases": [números]}}."""
PLANEA = f"""Eres un ensayista que planea un texto para escribirlo después sección a sección. Te dan el tema y unas notas
numeradas, copiadas de los documentos del autor. Devuelve el plan en JSON. Un comprobador lo revisará; cumple estas reglas:
- «tesis»: lo que el texto defiende, en una frase que alguien podría discutir. No «este ensayo trata de…».
- «secciones»: en el orden que convence. La primera plantea el problema; la última dice qué se sigue de todo lo anterior.
- «que_cuenta»: dos o tres frases con lo que explica la sección.
- «ideas»: una o dos por sección. Cada idea es una afirmación entera que la sección demuestra, no un tema.
- «notas»: los números de las notas que demuestran esa idea. Solo las que la dicen de verdad: léelas antes de ponerlas.
  La idea no puede decir más que sus notas: si las notas dan un precio, no demuestran que algo sea «más rentable».
- Reparte las notas: cada sección lleva al menos dos, y mejor si salen de documentos distintos.
- Una idea que no está en ninguna nota es una opinión: lleva «notas» vacía. Casi todas tienen que llevar notas.
- No pongas en el plan ninguna cifra, fecha ni nombre que no esté en las notas. Nada de lo que sepas por tu cuenta.
- No repitas la misma idea en dos secciones.

Ejemplo de la forma (las notas de ese ejemplo no son las tuyas):
{json.dumps(EJEMPLO, ensure_ascii=False)}"""
ESCRIBE = """Eres un ensayista que escribe en español una sección de un ensayo o informe. Devuelve SOLO los párrafos de la
sección: sin título, sin listas, sin notas al final, sin comentarios y sin Markdown.
- Los datos salen SOLO de las pruebas numeradas que te dan. Detrás de cada frase que use una prueba pon su número entre
  corchetes: «La mitad de los alumnos trabaja [2].»
- No des ninguna cifra, fecha, nombre, estudio ni ejemplo que no esté en las pruebas. Si falta un dato, no lo inventes:
  dilo sin él.
- Copia las cifras tal como están en la prueba. No hagas cuentas con ellas ni las redondees.
- Cuenta las pruebas con tus palabras. Si copias una frase entera, ponla entre comillas «» y sin cambiar nada.
- Lo que es opinión se dice como opinión: «cabe pensar», «parece razonable».
- Un párrafo por idea, separados por una línea en blanco. No repitas lo mismo con otras palabras.
- Explica por qué cada prueba lleva a la idea: un dato suelto no demuestra nada.
- Frases claras y concretas. Nada de «es importante destacar», «en la actualidad», «cabe mencionar», «en conclusión», ni
  de anunciar lo que vas a decir. No acabes resumiendo la sección.
- Sigue donde acabó la sección anterior, sin repetirla."""
CAMBIA = """El autor ha leído la sección y pide esto: {peticion}

Reescribe la sección entera con ese cambio. Lo demás, como estaba: lo que sostiene, las pruebas y sus números entre
corchetes. Devuelve solo los párrafos."""
PULE = """La sección tal como está:

{prosa}

Estas frases tienen problemas:

{frases}

Reescribe cada una (con su número) para corregir su problema, sin cambiar lo que sostiene y sin repetir palabras de las
frases vecinas. Conserva los números entre corchetes, como [1]: dicen de qué prueba sale cada cosa. Si falta uno, ponlo.
Si una frase da por cierto algo que no está en las pruebas, o sobra, devuélvela vacía. Devuelve JSON: {{"frases": [{{"n": número, "nueva": frase}}]}}."""
REESCRIBE = """Reescribe la sección entera corrigiendo esto, sin cambiar lo que sostiene:
{problemas}
Usa solo las pruebas que te di, con su número entre corchetes detrás de cada frase que las use. Devuelve solo los
párrafos."""


def encargar(idea):
    """El tema y las notas, contados al que planea."""
    historia = lectura.leer(idea.ghost)
    lineas = [f"El título: «{idea.titulo}»."] if idea.titulo else []
    lineas += [f"El tema: {idea.texto}", f"Tendrá {idea.escenas} secciones."]
    if historia.tesis:
        lineas.append(f"La tesis ya la ha decidido el autor, no la cambies: «{historia.tesis}».")
    if historia.ideas:
        lineas.append("El autor quiere que estén estas ideas, con estas mismas palabras:")
        lineas += [f"- {suya.texto}" for suya in historia.ideas.values()]
    if idea.peticiones:
        lineas += ["El autor pide, además:", *(f"- {peticion}" for peticion in idea.peticiones)]
    lineas += ["", "NOTAS"]
    for n, nota in enumerate(idea.material["notas"], 1):
        lineas.append(f"{n}. «{nota['texto']}» ({historia.fuentes[nota['fuente']].como_se_cita})")
    return "\n".join([*lineas, "", "Escribe el plan."])
