"""En qué año pasa un libro, si la idea no lo dice: el que haga falta para que quepa la vida de cada uno.

«El piano que le robaron a su madre en la guerra»: el modelo ponía el libro en 2024, la guerra en 1939 y a la madre naciendo en 1950. Y si se
le decía, la madre tenía al hijo con setenta años. Lo de entonces se queda donde está, y se mueve todo lo demás: la gente, con la edad que
tiene, y las escenas."""

from __future__ import annotations

import json
import re

from ghostwriter.escritor.novela.entonces import anos_de
from ghostwriter.escritor.novela.nombres import escenas_de, fichas_de
from ghostwriter.ia.esquemas import TXT, obj
from ghostwriter.textos.hace_anos import UN_ANO

YA_ERA = 18  # años que tenía, como mínimo, quien sale en lo que pasó antes del libro
A_LA_VEZ = 5  # años: lo que pasó tan cerca es de la misma época, y tampoco se mueve
TARDE, LO_NORMAL = {"madre": 48, "padre": 70}, 30  # años que se llevan con su hijo
ES_UN_NINO = re.compile(r"(?:(?:el|la|un|una) )?niñ[oa]\b", re.IGNORECASE)
CASI_IGUAL = 6  # años: lo que se llevan, como mucho, dos que eran amigos de niños
OTRO_ANO = """Un libro pasa ahora en otro año, y tú cuentas cómo es su mundo entonces: el mismo sitio, en una frase como la que te dan, con la moneda, los
trenes y la forma de llamar por teléfono que había ese año. En JSON."""


def ajustar(plan, idea, modelo):
    """Lleva el libro a la época en que ya habían nacido los que salen en lo de antes. Si el autor ha dicho algún año, no se toca."""
    if anos_de(idea):
        return
    _con_hijos_a_su_edad(plan)
    gente, fijos, faltan = _gente(plan), [], 0
    for suceso in fichas_de(plan, "antes_del_libro"):
        ano = next(iter(anos_de(suceso.get("fecha"))), None)
        for ficha in gente if ano else []:
            quien, que = str(ficha.get("nombre")), str(suceso.get("que"))
            if ano < ficha["nace"] and re.search(rf"\b{re.escape(quien)}\b", que) and modelo.le_pasa(quien, que, ano):
                fijos.append((ano, que))
                faltan = max(faltan, ficha["nace"] + YA_ERA - ano)
    if faltan:
        _mover(plan, faltan, fijos, modelo)


def con_amigos_de_su_edad(plan):
    """El guarda, «que era amigo del niño», le sacaba treinta años. Como el guarda ya es mayor, lo del niño pasó antes."""
    gente = _gente(plan)
    for nino in gente:
        if not ES_UN_NINO.match(str(nino.get("quien_es"))):
            continue
        suyo = re.compile(
            rf"\bamig[oa] (?:del niño|de la niña|de {re.escape(str(nino.get('nombre')))})\b", re.IGNORECASE
        )
        mayores = [ficha["nace"] for ficha in gente if suyo.search(str(ficha.get("quien_es")))]
        cuantos = nino["nace"] - max(mayores, default=nino["nace"])
        if cuantos > CASI_IGUAL:
            _llevar_antes(plan, nino, cuantos)


def _llevar_antes(plan, nino, cuantos):
    """Lo que pasó desde que nació, y los años de los que hablan las escenas."""
    fechas = [suceso.get("fecha") for suceso in fichas_de(plan, "antes_del_libro")]
    suyos = {ano for ano in anos_de(*fechas) if ano >= nino["nace"]}
    if suyos & _los_del_libro(plan):
        return  # acaba de pasar: el amigo es mayor de verdad
    nino["nace"] -= cuantos
    for clave in ("antes_del_libro", "secretos", "no_cambia", "capitulos"):
        if plan.get(clave):
            plan[clave] = json.loads(_antes(json.dumps(plan[clave], ensure_ascii=False), cuantos, suyos))


def _gente(plan):
    return [ficha for clase in ("personajes", "ausentes") for ficha in fichas_de(plan, clase) if ficha.get("nace")]


def _con_hijos_a_su_edad(plan):
    """El núcleo solo ve lo imposible, y a una madre que lo es con setenta años la deja pasar."""
    gente = {ficha.get("nombre"): ficha for ficha in _gente(plan)}
    for ficha in fichas_de(plan, "relaciones"):
        es = str(ficha.get("es") or "").removesuffix(" de")
        mayor, menor = gente.get(ficha.get("de")), gente.get(ficha.get("de_quien"))
        if es in TARDE and mayor and menor and menor["nace"] - mayor["nace"] > TARDE[es]:
            mayor["nace"] = menor["nace"] - LO_NORMAL


def _mover(plan, cuantos, fijos, modelo):
    """Todo, `cuantos` años antes, menos lo de entonces y quien ya tenía edad para vivirlo."""
    entonces, dicho = max(ano for ano, _ in fijos), " ".join(que for _, que in fijos)
    for ficha in _gente(plan):
        lo_vivio = re.search(rf"\b{re.escape(str(ficha.get('nombre')))}\b", dicho)
        if not (lo_vivio and ficha["nace"] <= entonces):
            ficha["nace"] -= cuantos
    los_del_libro = _los_del_libro(plan)
    for suceso in fichas_de(plan, "antes_del_libro"):
        if any(ano > entonces + A_LA_VEZ for ano in anos_de(suceso.get("fecha"))):
            suceso["fecha"] = _antes(suceso["fecha"], cuantos)
    movido = _antes(json.dumps(plan, ensure_ascii=False), cuantos, los_del_libro)
    plan.update(json.loads(movido))
    if los_del_libro:
        pide = f"EL MUNDO, COMO ESTABA: {plan.get('mundo')}\nEL AÑO EN QUE PASA AHORA: {min(los_del_libro) - cuantos}"
        mensajes = [{"role": "system", "content": OTRO_ANO}, {"role": "user", "content": pide}]
        plan["mundo"] = str(modelo.datos(mensajes, obj(mundo=TXT), 120).get("mundo") or "").strip() or plan["mundo"]


def _los_del_libro(plan):
    return set(anos_de(plan.get("empieza"), *(escena.get("fecha") for escena in escenas_de(plan))))


def _antes(texto, cuantos, solo=None):
    """Los años de un texto, `cuantos` antes. `solo`: los que se cambian; si no se dice, todos."""
    return UN_ANO.sub(lambda ano: str(int(ano[0]) - cuantos) if solo is None or int(ano[0]) in solo else ano[0], texto)
