"""Lo que el modelo necesita para escribir una escena: el libro, los personajes, el plan y cómo está todo."""

from __future__ import annotations

from ghostwriter.escritor import encargo

PSIQUE = {"deseo": "desea", "miedo": "teme"}


def pedido(historia, ghost, escena, estado, palabras):
    """`estado`: lo que dice el arnés de cómo está todo al empezar la escena."""
    describe = encargo.comentarios(ghost)
    gente = {persona["personaje"]: persona for persona in estado.get("gente", [])}
    presentes, donde, tiene_que_contar = _plan(historia, historia.escenas[escena], describe)
    presentes = presentes or estado.get("presentes") or []
    if not donde and estado.get("lugar"):
        donde = [_donde(historia, estado["lugar"])]
    apuntes = encargo.bloque(ghost, escena)
    clase = historia.genero.configuracion().es
    lineas = [f"{clase[0].upper()}{clase[1:]}: «{historia.titulo}». {describe.get('idea', '')}".strip(), ""]
    lineas += _personajes(historia, describe, gente)
    lineas += ["", _cual_es(historia, escena)]
    if apuntes.get("cuando"):
        lineas.append(f"Cuándo: {apuntes['cuando']}.")
    lineas += donde
    if presentes:
        lineas.append(f"En la escena están: {', '.join(presentes)}. Nadie más aparece ni habla.")
    if apuntes.get("que_pasa"):
        lineas.append(f"Lo que pasa: {apuntes['que_pasa']}")
    lineas += _lista("Tiene que quedar contado:", tiene_que_contar)
    lineas += _estado(estado, [gente[personaje] for personaje in presentes if personaje in gente])
    if estado.get("anterior"):
        anterior = estado["anterior"]
        lineas += ["", f"Así acaba la escena anterior («{anterior['titulo']}»):", anterior["final"]]
    lineas += ["", f"Escribe la escena entera, de unas {palabras} palabras."]
    return "\n".join(lineas)


def _lista(titulo, cosas):
    return [titulo, *(f"- {cosa}" for cosa in cosas)] if cosas else []


def _personajes(historia, describe, gente):
    psique = {}
    for quien, tipo, que, _ in historia.psique:
        psique.setdefault(quien, []).append(f"{PSIQUE.get(tipo, tipo)} {que}")
    lineas = ["Personajes:"]
    for personaje in historia.personajes:
        edad = gente.get(personaje, {}).get("edad")
        rasgos = "; ".join(rasgo for rasgo in (describe.get(personaje), *psique.get(personaje, [])) if rasgo)
        lineas.append(f"- {personaje}" + (f" ({edad})" if edad else "") + (f": {rasgos}" if rasgos else ""))
    return lineas


def _cual_es(historia, escena):
    datos, orden = historia.escenas[escena], list(historia.escenas)
    capitulo = f", del capítulo «{datos.capitulo}»" if datos.capitulo else ""
    return f"Escena {orden.index(escena) + 1} de {len(orden)}: «{datos.titulo}»{capitulo}."


def _plan(historia, datos, describe):
    """(quién está, dónde pasa, lo que tiene que quedar contado), según los «debe» de la escena."""
    presentes, donde, cuenta = [], [], []
    for piezas, _ in datos.debe:
        if piezas[0] == "en":
            donde.append(_donde(historia, piezas[1]))
        elif piezas[0] == "presentes":
            presentes = [pieza.strip(",") for pieza in piezas[1:]]
        else:
            cuenta.append(encargo.explicar(piezas, historia, describe))
    return presentes, donde, cuenta


def _donde(historia, lugar):
    dentro_de = historia.lugares.get(lugar)
    return f"Dónde: {lugar}" + (f" (en {dentro_de})" if dentro_de else "") + "."


def _estado(estado, presentes):
    saben = [
        f"{persona['personaje']}: " + "; ".join(f"«{secreto}»" for secreto in persona["sabe"])
        for persona in presentes
        if persona.get("sabe")
    ]
    llevan = [f"{persona['personaje']}: {', '.join(persona['lleva'])}" for persona in presentes if persona.get("lleva")]
    lineas = _lista("Lo que ya sabe cada uno al empezar (lo demás no lo sabe):", saben)
    lineas += _lista("Lo que lleva cada uno:", llevan)
    lector = (estado.get("lector") or {}).get("sabe")
    if lector:
        sabido = (f"«{cosa}»" if isinstance(cosa, str) else str(cosa) for cosa in lector)
        lineas.append("El lector ya sabe: " + "; ".join(sabido))
    return lineas
