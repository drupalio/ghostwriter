"""Lo que se arregla de un plan sin preguntar a nadie: nombres sin ficha, preguntas en desorden, el billete que está en la maleta.

Otro plan de veinte escenas son seis minutos, y casi siempre fallaba en algo de esto. Lo que es un fallo de la trama (quien cuenta
lo que no sabe, un muerto que vuelve) no se tapa: se lo dice el núcleo al modelo.
"""

from __future__ import annotations

from ghostwriter.escritor.novela.nombres import clave_de, escenas_de, fichas_de


def asentar(plan, _idea, _desde=None):
    """El plan, con cada cosa en su sitio. Lo cambia ahí mismo."""
    if not isinstance(plan, dict):
        return plan
    _con_sus_lugares(plan)
    _sin_parientes_de_fuera(plan)
    _con_sus_objetos(plan)
    for escena in escenas_de(plan):
        _con_todos(plan, escena)
    _preguntas_en_orden(plan)
    return plan


def _con_sus_lugares(plan):
    """Cada lugar, una vez, y todos los que se nombran."""
    fichas = {clave_de(ficha.get("nombre"), "lugar"): ficha for ficha in reversed(fichas_de(plan, "lugares"))}
    plan["lugares"] = list(reversed(fichas.values()))
    for ficha in plan["lugares"]:
        if clave_de(ficha.get("dentro_de"), "lugar") not in fichas:
            ficha["dentro_de"] = ""
    for escena in escenas_de(plan):
        lugar = escena.get("lugar")
        if lugar and clave_de(lugar, "lugar") not in fichas:
            fichas[clave_de(lugar, "lugar")] = nuevo = {"nombre": lugar, "dentro_de": ""}
            plan["lugares"].append(nuevo)


def _sin_parientes_de_fuera(plan):
    """Los ausentes sí cuentan: la maestra desaparecida es la madre de alguien."""
    quienes = _los_que_salen(plan) | {clave_de(uno.get("nombre"), "personaje") for uno in fichas_de(plan, "ausentes")}
    plan["relaciones"] = [
        ficha
        for ficha in fichas_de(plan, "relaciones")
        if {clave_de(ficha.get(quien), "personaje") for quien in ("de", "de_quien")} <= quienes
    ]


def _con_sus_objetos(plan):
    """Con ficha para cada objeto que sale, y cada uno donde lo puedan coger."""
    fichas = {clave_de(ficha.get("clave"), "objeto"): ficha for ficha in fichas_de(plan, "objetos")}
    plan["objetos"] = list(fichas.values())
    estreno = {}  # objeto -> (su primera acción, dónde)
    for escena in escenas_de(plan):
        for uno in fichas_de(escena, "objetos"):
            if clave := clave_de(uno.get("objeto"), "objeto"):
                estreno.setdefault(clave, (uno.get("accion"), escena.get("lugar") or ""))
                if clave not in fichas:
                    fichas[clave] = nuevo = {"clave": uno["objeto"], "que_es": "", "lo_tiene": "", "esta_en": ""}
                    plan["objetos"].append(nuevo)
    _fuera_de_otros(fichas)
    lugares = {clave_de(ficha.get("nombre"), "lugar") for ficha in plan["lugares"]}
    quienes = _los_que_salen(plan)
    for clave, ficha in fichas.items():
        accion, donde = estreno.get(clave, ("", ""))
        if clave_de(ficha.get("lo_tiene"), "personaje") not in quienes:
            ficha["lo_tiene"] = ""
        if ficha["lo_tiene"] and clave_de(ficha.get("esta_en"), "lugar") in lugares:
            ficha["lo_tiene"] = ""  # las dos cosas no puede ser: si tiene sitio, está en él
        if accion == "coge" and not ficha["lo_tiene"]:  # sale por primera vez cuando alguien lo coge: estaba allí
            ficha["esta_en"] = donde
        if clave_de(ficha.get("esta_en"), "lugar") not in lugares:
            ficha["esta_en"] = ""


def _fuera_de_otros(fichas):
    """El billete que está en la maleta empieza donde esté la maleta."""
    for _ in range(2):  # el billete, en el sobre; el sobre, en la maleta
        for ficha in fichas.values():
            dentro = fichas.get(clave_de(ficha.get("esta_en") or ficha.get("lo_tiene"), "objeto"))
            if dentro and dentro is not ficha:
                ficha.update(
                    lo_tiene=dentro.get("lo_tiene") or "", esta_en=dentro.get("esta_en") or "", dentro=dentro["clave"]
                )


def _con_todos(plan, escena):
    """Con todo el que hace algo en una escena entre sus presentes."""
    quienes = _los_que_salen(plan)
    hacen = [uno.get(clave) for uno in fichas_de(escena, "revelaciones") for clave in ("quien", "a")]
    hacen += [uno.get("quien") for uno in fichas_de(escena, "descubrimientos")]
    hacen += [uno.get(clave) for uno in fichas_de(escena, "objetos") for clave in ("quien", "a")]
    estan = {clave_de(uno, "personaje") for uno in escena.get("presentes") or []}
    for quien in filter(None, hacen):
        clave = clave_de(quien, "personaje")
        if clave in quienes and clave not in estan:
            estan.add(clave)
            escena["presentes"] = [*(escena.get("presentes") or []), quien]


def _preguntas_en_orden(plan):
    """Cada una se responde una vez, en una escena posterior a la que la plantea, y ya no vuelve a plantearse."""
    planteadas, respondidas = set(), set()
    for escena in escenas_de(plan):
        plantea = [una for una in escena.get("plantea") or [] if clave_de(una, "pregunta") not in respondidas]
        aqui = {clave_de(una, "pregunta") for una in plantea}
        # la que se plantea por primera vez en la misma escena que la responde se queda abierta
        responde = [
            una
            for una in escena.get("responde") or []
            if clave_de(una, "pregunta") not in respondidas | (aqui - planteadas)
        ]
        escena.update(plantea=plantea, responde=responde)
        planteadas |= aqui
        respondidas |= {clave_de(una, "pregunta") for una in responde}


def _los_que_salen(plan):
    return {clave_de(ficha.get("nombre"), "personaje") for ficha in fichas_de(plan, "personajes")}
