"""Que cada cosa se sepa en su escena: ni antes, ni sin decirla.

En el plan:

Se decide antes de escribir los capítulos (`lo_que_toca`), pero al contar un paso el modelo se adelanta, y en la tercera ya se veía quién no
estaba en la mina; o se lo calla, y se respondía «¿quién fue?» con Mateo negándose a soltar una libreta. Se arregla aquí, en el paso: a su
escena, por mucho que se le insista, cuenta lo que dice el paso.

Y al escribir cada escena, a la idea del autor se le quita lo que en ella no se sabe todavía (`la_idea`).
"""

from __future__ import annotations

from ghostwriter.escritor import encargo
from ghostwriter.escritor.novela.nombres import fichas_de
from ghostwriter.ia.esquemas import TXT, obj
from ghostwriter.manuscrito import prosa
from ghostwriter.textos import guion

CALLALO = """Corriges el plan de un libro. En uno de sus pasos se cuenta algo que el lector todavía no puede saber. Vuelve a contar el paso, en una
o dos frases y en presente, con la misma persona y en el mismo lugar, pero sin que eso se sepa ni se insinúe: que haga algo que la acerque a
ello. Devuelve solo eso, en JSON."""

# Pedirle la idea «sin lo que no se sabe» no sirve: la copia entera. Si antes dice qué se descubre, lo deja fuera.
AL_EMPEZAR = """Lees la idea de un libro y cuentas cómo está todo antes de que nadie descubra nada. En JSON:
- "tono": el género, el tono o la época que pide el autor, con sus palabras. Vacío si no pide nada.
- "descubre": lo que en la idea se descubre, se averigua, se encuentra o se comprende. Todo, con sus palabras.
- "empieza": quién es el protagonista, dónde está y lo que ya sabe todo el mundo. Una frase en presente, solo con lo que dice la idea, sin
inventar nada. De lo que has puesto en "descubre", ni una palabra: el protagonista todavía no lo sabe, y no sospecha nada."""


def lo_que_se_tiene_que_saber(plan, toca):
    """Lo que una escena tiene que dejar dicho: los secretos que salen y lo que se responde, con su pregunta."""
    secretos = {ficha["clave"]: ficha.get("que") for ficha in fichas_de(plan, "secretos")}
    respuestas = {
        ficha["clave"]: f"{ficha.get('pregunta')} {ficha['respuesta']}"
        for ficha in fichas_de(plan, "preguntas")
        if ficha.get("respuesta")
    }
    dichos = [*map(secretos.get, toca["secretos"]), *map(respuestas.get, toca["responde"])]
    return [dicho for dicho in dichos if dicho]


def poner_a_su_tiempo(plan, pasos, toca, modelo):
    """`toca`: lo que se sabe en cada escena, desde la primera de estos pasos hasta el final del libro."""
    de_cada_una = [lo_que_se_tiene_que_saber(plan, una) for una in toca]
    for n, paso in enumerate(pasos):
        despues = [dicho for dichos in de_cada_una[n + 1 :] for dicho in dichos if dicho not in de_cada_una[n]]
        if adelantado := next((dicho for dicho in despues if modelo.delata(paso["que"], dicho)), None):
            paso["que"] = _sin_decir(adelantado, paso, modelo) or paso["que"]
        for dicho in de_cada_una[n]:
            if not modelo.deja_dicho(paso["que"], dicho):
                paso["que"] = f"{paso['que'].rstrip()} Y aquí se sabe esto: {dicho}"


def lo_que_ignoran(historia, escena):
    """{quién: lo que descubre, o le cuentan, en una escena de después}, de los que están en esta."""
    orden, estan, salida = list(historia.escenas), guion.presentes(historia.escenas[escena]), {}
    for otra in orden[orden.index(escena) + 1 :]:
        for piezas, _ in historia.escenas[otra].debe:
            quien = {"descubre": piezas[1:2], "revela": piezas[4:5]}.get(piezas[0])
            if quien and quien[0] in estan and piezas[2] in historia.secretos:
                salida.setdefault(quien[0], []).append(historia.secretos[piezas[2]])
    return salida


def la_idea(historia, ghost, escena, modelo):
    """La del autor, sin las frases que cuentan lo que alguno de los que están no sabe todavía. Decía que en el rollo «se ve atracar a una
    lancha», y Amparo recordaba esa imagen cinco escenas antes de proyectarlo. Si no queda ninguna, cómo está todo al empezar."""
    idea = encargo.comentarios(ghost).get("idea") or ""
    secretos = sorted({secreto for suyos in lo_que_ignoran(historia, escena).values() for secreto in suyos})
    calla = lambda dicho: not any(modelo.delata(dicho, secreto) for secreto in secretos)
    quedan = " ".join(frase for frase in prosa.frases(idea) if calla(frase))
    if quedan or not idea:
        return quedan
    empieza = _al_empezar(idea, modelo)
    return empieza if empieza and calla(empieza) else idea


def _al_empezar(idea, modelo):
    mensajes = [{"role": "system", "content": AL_EMPEZAR}, {"role": "user", "content": f"LA IDEA: {idea}"}]
    dicho = modelo.datos(mensajes, obj(tono=TXT, descubre=TXT, empieza=TXT), 300)
    partes = [str(dicho.get(clave) or "").strip().rstrip(".") for clave in ("tono", "empieza")]
    return "".join(f"{parte}. " for parte in partes if parte).strip() if partes[1] else ""


def _sin_decir(que, paso, modelo):
    pide = f"EL PASO, que es de {paso['quien']} y pasa en {paso['donde']}: {paso['que']}\n\nTODAVÍA NO SE PUEDE SABER: {que}"
    mensajes = [{"role": "system", "content": CALLALO}, {"role": "user", "content": pide}]
    nuevo = modelo.datos(mensajes, obj(que=TXT), 200).get("que") or ""
    return nuevo if paso["quien"] in nuevo and not modelo.delata(nuevo, que) else ""
