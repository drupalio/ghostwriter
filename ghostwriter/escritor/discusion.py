"""El último paso de un texto que defiende algo: la IA intenta echarlo abajo, y el autor decide a qué contesta.

No bloquea nada: el texto ya está en la historia, y se puede dejar como está. Si el autor quiere contestar, la IA añade un párrafo
donde toca y rehace la conclusión, y las dos cosas esperan su aprobación como cualquier otra parte.
"""

from __future__ import annotations

from ghostwriter.escritor.adversario import del_texto
from ghostwriter.lenguaje.modelo import ErrorGhost


def toca(mesa):
    """Si el texto está entero, defiende algo y nadie ha intentado aún echarlo abajo tal como está."""
    escenas, prosas, estado = mesa.leer()
    dicha = estado["discusion"]
    return bool(
        _entero(escenas, prosas)
        and not estado["por_aprobar"]
        and mesa.genero.defiende
        and (dicha is None or dicha["huella"] != del_texto.huella(prosas))
    )


def para_el_autor(mesa, escenas, prosas, estado):
    """Lo que enseña la pantalla. `cambiado`: el texto ya no es el que se discutió. `entero`: no le falta ninguna parte."""
    if not mesa.genero.defiende:
        return None
    dicha, entero = estado["discusion"], _entero(escenas, prosas)
    if dicha is None:
        return {"hecha": False, "entero": entero}
    return {**dicha, "hecha": True, "entero": entero, "cambiado": dicha["huella"] != del_texto.huella(prosas)}


def _entero(escenas, prosas):
    return bool(escenas) and all(escena in prosas for escena in escenas)


def intentar(pasos, mesa):
    """Lo que hace la IA, en su hilo."""
    _, prosas, estado = mesa.leer()
    historia, carpeta = mesa.historia_con_su_texto(), mesa.original.ruta.parent
    vistas = estado["no_hace_falta"]
    dicha = del_texto.discutir(historia, prosas, carpeta, pasos.escritor(mesa).modelo, pasos.decir(mesa), vistas)
    with mesa.estado.cambiar() as estado:
        estado["discusion"] = dicha


# Lo que pide el autor


def refutar(pasos, mesa, _pide):
    historia = mesa.historia()
    if not historia.genero.defiende:
        raise ErrorGhost("este texto no defiende nada: no hay qué refutar")
    if not mesa.leer()[1] and not historia.ideas and not historia.tesis:
        raise ErrorGhost("todavía no hay nada que refutar: di antes qué quieres demostrar")
    pasos.trabajar(mesa, lambda: intentar(pasos, mesa))


def no_hace_falta(_pasos, mesa, pide):
    """El autor no quiere contestar a esa objeción. No se le vuelve a sacar."""
    with mesa.estado.cambiar() as estado:
        fuera = [una for una in _pendientes(estado) if una["id"] == pide.get("objecion")]
        estado["no_hace_falta"] += [una["objecion"] for una in fuera]
        _quitar(estado, fuera)


def contestar(pasos, mesa, pide):
    """`cuales`: las objeciones que el autor quiere contestar. `tesis`: lo que defiende, si también lo cambia. Si aún falta texto,
    solo se apuntan: las contestará la parte que toque, al escribirla."""
    escenas, prosas, estado = mesa.leer()
    elegidas = [una for una in _pendientes(estado) if una["id"] in (pide.get("cuales") or [])]
    if not elegidas:
        raise ErrorGhost("marca al menos una objeción")
    entero = _entero(escenas, prosas)
    if entero:
        pasos.exigir_que_pueda(mesa)
    ghost = del_texto.con_objeciones(mesa.original.abrir().ghost, elegidas)
    mesa.original.declarar(del_texto.con_tesis(ghost, pide["tesis"]) if pide.get("tesis") else ghost)
    with mesa.estado.cambiar() as estado:
        _quitar(estado, elegidas)
        if pide.get("tesis"):
            estado["discusion"]["tesis"] = None
    if entero:
        pasos.trabajar(mesa, lambda: escribir_las_respuestas(pasos, mesa))


def por_contestar(mesa):
    """{parte: [objeciones]}: lo que el autor quiso contestar y el texto aún no contesta."""
    por_aprobar = mesa.leer()[2]["por_aprobar"]
    faltan = del_texto.por_contestar(mesa.historia_con_su_texto(), mesa.leer()[1])
    return {escena: suyas for escena, suyas in faltan.items() if escena not in por_aprobar}


def escribir_las_respuestas(pasos, mesa):
    """Un párrafo en cada parte a la que le han objetado algo y, al final, la conclusión, que cuenta con ello."""
    ultima = list(mesa.leer()[0])[-1]
    for escena, nombres in por_contestar(mesa).items():
        if escena != ultima:
            pasos.una_escena(
                mesa, escena,
                lambda escritor, vez, escena=escena, nombres=nombres: escritor.contestar(escena, nombres, vez),
                pasos.otra_vez(mesa),
            )  # fmt: skip
    pasos.una_escena(mesa, ultima, lambda escritor, vez: escritor.concluir(ultima, vez), pasos.otra_vez(mesa))


def _pendientes(estado):
    return (estado["discusion"] or {}).get("objeciones", [])


def _quitar(estado, fuera):
    if estado["discusion"]:
        estado["discusion"]["objeciones"] = [una for una in _pendientes(estado) if una not in fuera]
