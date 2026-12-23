"""Color de ojos y de pelo."""

from __future__ import annotations

import re

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.lenguaje import sintaxis

COLOR = {
    "negr": "negro",
    "azabache": "negro",
    "azul": "azul",
    "verd": "verde",
    "gris": "gris",
    "castañ": "castaño",
    "pard": "pardo",
    "marr": "marrón",
    "avellana": "avellana",
    "miel": "miel",
    "rubi": "rubio",
    "dorad": "rubio",
    "moren": "moreno",
    "pelirroj": "pelirrojo",
    "rojiz": "pelirrojo",
    "roj": "rojo",
    "blanc": "blanco",
    "cano": "blanco",
}
_COLOR = (
    r"(?:(?:negr|castañ|pard|rubi|dorad|moren|pelirroj|rojiz|roj|blanc|canos|can)[oa]s?|azul(?:es)?|verdes?|gris(?:es)?|"
    r"marr[oó]n(?:es)?|azabache|avellana|miel)"
)
RASGO = re.compile(
    rf"\b(ojos|cabellos?|cabellera|melena|pelo|barba|bigotes?)(?:,? (?!y\b|con\b|de\b|en\b)\w+){{0,2}}?,?"
    rf"(?: de color| de un| de)? ({_COLOR})\b(?!-)(?! de (?:ira|rabia|llorar|sangre))",
    re.IGNORECASE,
)
RASGOS = """Lees un trozo de novela con una descripción marcada entre «» y dices de quién es ese rasgo físico.
Si el trozo no lo deja claro, es de otra persona. Responde solo con la letra."""
RASGOS2 = """Lees un trozo de novela con una descripción marcada entre «» y dices de quién es ese rasgo físico.
- pista: primero, las palabras del trozo que dicen de quién se habla.
- de: el personaje de la lista. Si es de alguien que no está en la lista o no queda claro, «otro»."""
DE_LLORAR = ("rojo", "blanco", "moreno")  # ojos de haber llorado o en blanco: no es su color


def buscar_rasgos(texto, personajes, modelo):
    """El patrón encuentra la descripción y la IA solo dice de quién es. Ante la duda calla."""
    plano, rasgos = sintaxis.limpio(texto), {}
    for m in RASGO.finditer(plano):
        cual = re.sub(r"cabell.*|melena", "pelo", m[1].lower()).rstrip("s")
        color = next(nombre for principio, nombre in COLOR.items() if m[2].lower().startswith(principio))
        if cual == "ojo" and color in DE_LLORAR:
            continue
        quien = _de_quien(plano, m, personajes, modelo)
        if quien:
            parte = "los ojos" if cual == "ojo" else cual
            cita = plano[max(0, m.start() - 30) : m.end() + 20].partition(" ")[2].rpartition(" ")[0]
            rasgos.setdefault(f'dato {sintaxis.entrecomillar(quien)} "color de {parte}" "{color}"', cita)
    return [f'{rasgo} | "{cita}"' for rasgo, cita in rasgos.items()]


def _de_quien(plano, m, personajes, modelo):
    """Solo valen los personajes nombrados cerca, y si dos preguntas distintas coinciden."""
    trozo = f"{plano[max(0, m.start() - 700) : m.start()]}«{m[0]}»{plano[m.end() : m.end() + 250]}"
    cerca = [personaje for personaje in personajes if re.search(rf"\b{re.escape(personaje.split()[0])}\b", trozo)][:8]
    if not cerca:
        return None
    opciones = [*cerca, "otra persona o no se sabe"]
    pesos = ollama.pesar(ollama.sondear("¿De quién es el rasgo marcado?", trozo, opciones, modelo, RASGOS), 1)
    peso, quien = max(zip(pesos, cerca), key=lambda candidato: candidato[0])
    if peso < 0.9:
        return None
    respuesta = ollama.pedir_o(
        {"de": ""},
        RASGOS2,
        f"Personajes: {', '.join(personajes)}\n\n{trozo}",
        esquemas.obj(pista=TXT, de=esquemas.uno_de([*personajes, "otro"])),
        modelo,
    )
    return quien if respuesta["de"] == quien else None
