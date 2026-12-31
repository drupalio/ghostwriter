"""Los misterios que un plan plantea sin querer: que cada uno tenga su respuesta, y una escena en la que se sepa.

«Amparo ve que la caja fuerte tiene la puerta abollada», decía uno, y ni él ni el libro llegaban a contar quién la había abierto."""

from __future__ import annotations

from ghostwriter.escritor.novela.nombres import clave_de, escenas_de, fichas_de
from ghostwriter.ia.esquemas import TXT, obj, uno_de

SE_DICE = (("secretos", "que"), ("preguntas", "pregunta"), ("preguntas", "respuesta"), ("antes_del_libro", "que"))
TRES = 3  # como mucho: cada uno ocupa sitio en otra escena
RESUELVE = """En el plan de una novela hay algo que hizo alguien, y no se dice quién. Lo decides tú: quién de sus personajes fue, el que más sentido tenga
con todo lo demás. «respuesta»: quién lo hizo y para qué, en una frase corta y en pasado, con su nombre. «cosa»: de qué trata, en una sola palabra
(página, llave). Lo que el plan ya cuenta no cambia. En JSON."""


def atar(plan, idea, modelo):
    """Le pone al plan una pregunta, con su respuesta, por cada misterio que no la tenga. Dónde se responde lo decide `repaso`."""
    escenas = escenas_de(plan)
    gente = [str(ficha["nombre"]) for ficha in fichas_de(plan, "personajes") if ficha.get("nombre")]
    sabido, puestos = _todo_lo_que_dice(plan, idea), 0
    for escena in escenas[:-1] if gente else []:
        for pregunta in modelo.misterios(str(escena.get("que_pasa") or "")):
            if puestos == TRES or modelo.lo_dice_el_plan(pregunta, sabido):
                continue
            ficha = _resuelto(pregunta, sabido, gente, plan, modelo)
            if ficha:
                plan["preguntas"] = [*fichas_de(plan, "preguntas"), ficha]
                escena["plantea"] = [*(escena.get("plantea") or []), ficha["clave"]]
                sabido, puestos = f"{sabido}\n{ficha['respuesta']}", puestos + 1


def _todo_lo_que_dice(plan, idea):
    """Lo que ya se sabe al acabar el libro, según el plan."""
    dichos = [str(ficha.get(campo) or "") for clase, campo in SE_DICE for ficha in fichas_de(plan, clase)]
    return "\n".join([idea, *dichos, *(str(escena.get("que_pasa") or "") for escena in escenas_de(plan))])


def _resuelto(pregunta, sabido, gente, plan, modelo):
    """La ficha de la pregunta, o None si lo que contesta el modelo no cabe con el resto."""
    pide = f"EL PLAN:\n{sabido}\n\nLO QUE NO SE DICE: {pregunta}"
    mensajes = [{"role": "system", "content": RESUELVE}, {"role": "user", "content": pide}]
    dicho = modelo.datos(mensajes, obj(quien=uno_de(gente), respuesta=TXT, cosa=TXT), 120)
    respuesta, quien = str(dicho.get("respuesta") or "").strip(), dicho.get("quien")
    if not respuesta or quien not in respuesta or not modelo.cabe_en(respuesta, sabido):
        return None
    return {"clave": _clave(str(dicho.get("cosa") or ""), plan), "pregunta": pregunta, "respuesta": respuesta}


def _clave(cosa, plan):
    """Una que no sea ya la de otra cosa: un objeto y una pregunta no se pueden llamar igual."""
    clases = ("secretos", "preguntas", "objetos")
    usadas = {clave_de(ficha.get("clave"), "pregunta") for clase in clases for ficha in fichas_de(plan, clase)}
    clave = (cosa.split() or ["quien"])[0].lower()
    while clave_de(clave, "pregunta") in usadas:
        clave = f"quien_{clave}"
    return clave
