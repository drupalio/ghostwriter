"""Los hechos de una historia, como los lee Lean: el contrato «estado-formal»."""

from __future__ import annotations

import hashlib
import json
from collections import Counter

from ghostwriter.contratos import contratos
from ghostwriter.lenguaje.modelo import CONFIRMADO
from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.lenguaje.vocabulario import DE_OBJETO, EVENTOS_LEY
from ghostwriter.nucleo import edades, leyes_propias, perspectiva, predicados, saber, tiempo

ACCION = {"coge": "take", "usa": "use", "da": "give", "deja": "drop", "destruye": "destroy", "muestra": "show"}
CLASES = (
    "present place date weekday after during born age parent same death knowledge value object object_start body narrator "
    "event world_rule law happens property"
).split()
EFECTO = {"causa": "causes", "puede": "allows", "impide": "prevents"}
CLASE = {"personaje": "character", "objeto": "object", "lugar": "place", "secreto": "secret"}
PREGUNTA = {
    "presente": "present",
    "en": "in",
    "tiene": "has",
    "vivo": "alive",
    "muerto": "dead",
    "sabe": "knows",
    "edad": "age",
    **dict.fromkeys(EVENTOS_LEY, "happens"),
}


def de_nucleo(nucleo, contexto=None, antes=None):
    """La petición entera. `antes`: el núcleo de la historia sin reescribir, para saber qué se ha roto al cambiarla."""
    pide = "validate_rewrite" if antes else "validate_narrative_state"
    mensaje = {"engine": "lean", "operation": pide, "context_id": contexto, **_estado(nucleo)[0]}
    if antes:
        mensaje["before"] = _estado(antes)[0]
    return contratos.sellar("estado-formal", mensaje)


def lineas(nucleo):
    """{id de un hecho: Hecho}, para volver del dictamen a lo que está escrito."""
    return _estado(nucleo)[1]


def _estado(nucleo):
    historia, hechos = nucleo.historia, _Hechos()
    for clase in (_escenas, _personas, _saberes, _cosas, _mundo, _leyes):
        clase(nucleo, hechos)
    estado = {
        "entities": {
            "characters": list(historia.personajes),
            "places": [{"name": lugar, "inside": fuera} for lugar, fuera in historia.lugares.items()],
            "objects": list(historia.objetos),
            "secrets": list(historia.secretos),
            "trips": [{"a": a, "b": b, "minutes": minutos} for a, b, minutos in historia.viajes],
        },
        "scenes": [_ficha(nucleo, escena) for escena in historia.escenas.values()],
        "facts": hechos.por_clase,
        "timeline": _cronologia(nucleo),
    }
    return estado, hechos.lineas


def _ficha(nucleo, escena):
    return {
        "id": escena.id,
        "order": nucleo.cronologia.index(escena.id),
        "duration": escena.dura,
        "chapter": escena.capitulo,
        "exempt": list(escena.intencional),
    }


def _cronologia(nucleo):
    """Una que cumpla todo lo aceptado, en el orden del libro mientras nada diga otra cosa."""
    inicio, orden = nucleo.inicio, nucleo.cronologia
    modelo = nucleo.motor.cronologia([inicio[a] <= inicio[b] for a, b in zip(orden, orden[1:])])
    valor = lambda variable: modelo.eval(variable, model_completion=True).as_long() if modelo is not None else 0
    return {
        "scenes": [[escena, valor(minuto)] for escena, minuto in inicio.items()],
        "births": [[personaje, valor(dia)] for personaje, dia in nucleo.nace.items()],
    }


class _Hechos:
    """Los va juntando por clase, con un id que no cambia aunque se muevan las líneas."""

    def __init__(self):
        self.por_clase, self.lineas, self._vistos = {clase: [] for clase in CLASES}, {}, Counter()

    def pon(self, clase, hecho, **campos):
        propios = {campo: valor for campo, valor in campos.items() if campo not in ("position", "since")}
        firma = json.dumps([clase, hecho and hecho.escena, propios], ensure_ascii=False, sort_keys=True)
        self._vistos[firma] += 1
        ident = f"{clase}-{hashlib.sha256(f'{firma}{self._vistos[firma]}'.encode()).hexdigest()[:10]}"
        self.lineas[ident] = hecho
        certeza, linea = (hecho.certeza, hecho.linea) if hecho else (CONFIRMADO, 0)
        campos = {campo: valor for campo, valor in campos.items() if valor is not None}
        self.por_clase[clase].append({"id": ident, "certainty": certeza, "line": linea, **campos})


def _escenas(nucleo, hechos):
    for escena in nucleo.historia.escenas.values():
        for quien, hecho in escena.quienes.items():
            hechos.pon("present", hecho, who=quien, scene=escena.id)
        if escena.lugar:
            hechos.pon("place", escena.lugar[1], scene=escena.id, place=escena.lugar[0])
        if escena.cuando:
            hechos.pon("date", escena.cuando[2], scene=escena.id, windows=[list(escena.cuando[:2])])
        if escena.sin_anio:
            ventanas = [list(ventana) for ventana in tiempo.ventanas_sin_anio(nucleo, escena)]
            hechos.pon("date", escena.sin_anio[-1], scene=escena.id, windows=ventanas)
        if escena.dia:
            hechos.pon("weekday", escena.dia[1], scene=escena.id, weekday=escena.dia[0])
        for otra, minimo, maximo, hecho in escena.tras:
            hechos.pon("after", hecho, scene=escena.id, other=otra, min=minimo, max=maximo)
        for otra, hecho in escena.durante:
            hechos.pon("during", hecho, scene=escena.id, other=otra)
    for escena in nucleo.libro.escenas.values():
        if narrador := perspectiva.de_escena(nucleo.libro, escena):
            hechos.pon("narrator", narrador[1], who=narrador[0], scene=escena.id)


def _personas(nucleo, hechos):
    historia = nucleo.historia
    for personaje, nacio in historia.personajes.items():
        if nacio:
            hechos.pon("born", nacio[2], who=personaje, **{"from": nacio[0].toordinal(), "to": nacio[1].toordinal()})
    for escena in historia.escenas.values():
        for personaje, anios, hecho in escena.edades:
            entre = edades.nacio_entre(escena, anios) if escena.cuando else (None, None)
            hechos.pon("age", hecho, who=personaje, years=anios, scene=escena.id, born_after=entre[0], born_by=entre[1])
    for mayor, menor, _, hecho in edades.padres_e_hijos(nucleo):
        hechos.pon("parent", hecho, parent=mayor, child=menor)
    for a, b, hecho in historia.identidades:
        hechos.pon("same", hecho, a=a, b=b, scene=hecho.escena)
    for verbo, de_quien, cual, valor, hecho in historia.datos:
        dato = {"subject": de_quien, "property": llano(cual), "value": llano(valor), "scene": hecho.escena}
        hechos.pon("value", hecho, **dato, change=verbo == "cambia")


def _saberes(nucleo, hechos):
    for personaje, secreto, hecho in nucleo.historia.sabidos:
        hechos.pon("knowledge", hecho, who=personaje, secret=secreto, mode="always", scene="", position=0, since=0)
    for escena in nucleo.historia.escenas.values():
        for i, (verbo, personaje, secreto, oyentes, hecho) in enumerate(escena.saberes, 1):
            comun = {"secret": secreto, "scene": escena.id, "position": i}
            descubre = verbo == "descubre"
            desde = saber.se_lo_cuentan(escena, i, personaje, secreto) if descubre else 0
            hechos.pon("knowledge", hecho, who=personaje, mode="learns" if descubre else "uses", since=desde, **comun)
            for oyente in oyentes:
                hechos.pon("knowledge", hecho, who=oyente, mode="hears", since=0, **comun)


def _cosas(nucleo, hechos):
    historia = nucleo.historia
    for objeto, empieza in historia.objetos.items():
        if empieza:
            donde = {"holder" if empieza[0] == "persona" else "place": empieza[1]}
            hechos.pon("object_start", historia.fichas.get(("objeto", objeto)), object=objeto, **donde)
    for puesto, (verbo, args, porque, hecho) in enumerate(historia.sucesos):
        if verbo == "muere":
            hechos.pon("death", hecho, who=args[0], scene=hecho.escena)
        elif verbo in ("sufre", "sana"):
            sana, donde = verbo == "sana", hecho.escena
            hechos.pon("body", hecho, who=args[0], wound=args[1], scene=donde, position=puesto, heals=sana)
        elif verbo in DE_OBJETO:
            _de_objeto(nucleo, hechos, puesto, verbo, args, porque, hecho)


def _de_objeto(nucleo, hechos, puesto, verbo, args, porque, hecho):
    lugar = nucleo.historia.escenas[hecho.escena].lugar
    quien = args[0] if DE_OBJETO[verbo] else None
    acaba = {}
    if verbo in ("coge", "usa", "da"):
        acaba["holder"] = args[3] if verbo == "da" else quien
    elif verbo == "deja":
        acaba["place"] = args[3] if len(args) > 3 else lugar and lugar[0]
    hechos.pon(
        "object", hecho, action=ACCION[verbo], object=args[DE_OBJETO[verbo]], who=quien, scene=hecho.escena,
        position=puesto, explained=bool(porque), **acaba,
    )  # fmt: skip


def _mundo(nucleo, hechos):
    for verbo, args, porque, hecho in nucleo.historia.sucesos:
        if verbo in ("ocurre", "evita"):
            quien = args[1] if len(args) > 1 else None
            como = {"avoided": verbo == "evita", "explained": bool(porque)}
            hechos.pon("event", hecho, event=args[0], who=quien, scene=hecho.escena, **como)
    for causas, efecto, resultado, _, hecho in nucleo.historia.reglas:
        hechos.pon("world_rule", hecho, causes=list(causas), effect=EFECTO[efecto], result=resultado)


def _leyes(nucleo, hechos):
    """Las leyes del escritor y, si hay alguna, todo aquello por lo que pueden preguntar."""
    historia = nucleo.historia
    leyes = [ley for ley in historia.leyes if not leyes_propias.son_demasiadas(nucleo, ley)]
    if not leyes:
        return
    pregunta = lambda literal: _literal(historia, literal)
    for ley in leyes:
        hechos.pon(
            "law", ley.hecho, name=ley.nombre, explanation=ley.explicacion,
            variables=[{"name": variable, "kind": CLASE[clase]} for variable, clase in ley.variables.items()],
            condition=[pregunta(literal) for literal in ley.condicion], conclusion=pregunta(ley.conclusion),
            before=ley.plazo if ley.modo == "antes" else None, during=ley.plazo if ley.modo == "durante" else None,
        )  # fmt: skip
    for suceso, args, hecho in predicados.lo_escrito(historia):
        if suceso in EVENTOS_LEY or suceso == "ocurre":
            hechos.pon("happens", hecho, name=suceso, args=[arg for arg in args if arg], scene=hecho.escena)
    for propiedad, de_quien, valor, _, _, hecho in historia.valores:
        numero = float(valor) if historia.propiedades[propiedad][1] == "Número" else None
        dicho = {"subject": de_quien, "value": str(valor), "number": numero, "scene": hecho.escena}
        hechos.pon("property", hecho, name=propiedad, **dicho)


def _literal(historia, literal):
    """«¬ edad p < 18» como {"negated": true, "kind": "age", "args": ["p"], "op": "<", "number": 18}."""
    negado, (predicado, args, operador, valor) = literal
    clase = PREGUNTA.get(predicado) or ("occurs" if predicado in historia.posibles else "property")
    pregunta = {"negated": negado, "kind": clase, "name": predicado, "args": list(args)}
    if operador:
        pregunta |= {"op": operador, "value": str(valor).removesuffix(".0")}
    if isinstance(valor, float):
        pregunta["number"] = valor
    return pregunta
