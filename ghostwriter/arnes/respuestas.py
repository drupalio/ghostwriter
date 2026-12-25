"""Las piezas de lo que contesta el arnés: avisos, pendientes, señales y pistas."""

from __future__ import annotations

import re

from ghostwriter.arnes import texto
from ghostwriter.lenguaje.vocabulario import APORTADO, ESCENARIO
from ghostwriter.manuscrito import anotaciones, citas, dialogos, partes
from ghostwriter.textos.avisos import CLASES


def donde(mensaje, ghost, md, origen):
    """Un error de lectura con su sitio: la línea de la teoría, o la anotación y la escena del texto."""
    m = re.match(r"línea (\d+): (.*)", mensaje, re.S)
    if not m:
        return {"error": mensaje}
    numero, motivo = int(m[1]), m[2]
    if numero in origen:
        return {"error": motivo, "donde": "texto", **_en_el_texto(md, *origen[numero])}
    lineas = ghost.split("\n")
    if numero <= len(lineas):
        return {"error": motivo, "donde": "teoria", "linea": numero, "texto": lineas[numero - 1].strip()}
    return {"error": motivo, "donde": "texto"}


def _en_el_texto(md, linea, desde, hasta):
    """La escena y la línea de una anotación que ocupa las columnas [desde, hasta) de una línea del texto."""
    lineas = md.split("\n")
    inicio = sum(len(anterior) + 1 for anterior in lineas[: linea - 1])
    escena, primera = None, 1
    for ident, a, _ in partes.tramos(md):
        if md.rfind("\n", 0, a) + 1 <= inicio:
            escena, primera = ident, md.count("\n", 0, a) + 1
    return {"escena": escena, "linea_en_escena": linea - primera + 1, "anotacion": lineas[linea - 1][desde:hasta]}


def _hecho(hecho, origen):
    del_texto = hecho.linea in origen
    salida = {"escena": hecho.escena, "hecho": hecho.texto, "donde": "texto" if del_texto else "teoria"}
    if hecho.cita:
        salida["cita"] = hecho.cita
    if not del_texto:
        salida["linea"] = hecho.linea
    return salida


def avisos(carpeta, nucleo, origen, resueltos=(), del_texto=()):
    """Lo que no cuadra. `resueltos`: lo que a solas no se explica y otro libro de la saga sí. `del_texto`: lo que
    dice la comprobación de su género (textos/avisos.py)."""

    def aviso(clase, motivo, hechos, **mas):
        return {"clase": clase, **mas, "motivo": motivo, "hechos": [_hecho(hecho, origen) for hecho in hechos]}

    salida = []
    for choque in nucleo.conflictos:
        regla = choque.regla
        contradiccion = aviso("contradiccion", regla.motivo, choque.hechos, tipo=regla.tipo)
        salida.append({**contradiccion, "pista": regla.pista or "corrige uno de los hechos"})
    for motivo, hecho in nucleo.sin_explicar:
        if motivo not in resueltos:
            salida.append(aviso("sin_explicar", motivo, [hecho]))
    for regla in nucleo.sin_resolver:
        salida.append(aviso("sin_resolver", "Z3 no pudo decidir: " + regla.motivo, regla.hechos))
    if nucleo.historia.manuscrito:
        for hecho in citas.citas_perdidas(nucleo.historia, carpeta):
            if hecho.linea not in origen:
                salida.append(aviso("cita", "esta cita no está en el texto", [hecho]))
    decir = nucleo.historia.genero.decir
    for uno in del_texto:
        if not CLASES[uno.clase].falta:
            sitio = {"escena": uno.parte, **({"cita": uno.frase} if uno.frase else {})}
            hechos = [_hecho(hecho, origen) for hecho in uno.hechos] or [sitio]
            salida.append({"clase": uno.clase, "motivo": decir(uno.motivo), "hechos": hechos})
    return salida


def pendiente(nucleo, resueltos=(), del_texto=()):
    """Lo que falta para que el libro esté completo."""
    del_plan = [{"clase": "plan", "escena": escena, "falta": falta} for escena, falta, _ in nucleo.por_escribir]
    abierto = [
        {"clase": "abierto", "motivo": motivo, "escena": hecho.escena}
        for motivo, hecho in nucleo.abiertos
        if motivo not in resueltos
    ]
    apuntado = [{"clase": "pendiente", "motivo": motivo} for motivo, _ in nucleo.historia.pendientes]
    decir = nucleo.historia.genero.decir
    sueltos = [{"clase": "suelto", "motivo": decir(uno.motivo)} for uno in del_texto if CLASES[uno.clase].falta]
    return del_plan + abierto + sueltos + apuntado


def senales(del_libro):
    """Las señales de un libro con los demás de su saga, dichas para el modelo."""

    def nombres(libros):
        return [f"libro {libro['numero']}, «{libro['titulo']}»" for libro in libros]

    salida = {}
    if del_libro["provocadas"]:
        salida["afecta_a"] = [
            {
                "que": senal["tipo"],
                "a": nombres(senal["para"]),
                "motivo": senal["texto"],
                "acaba_de_pasar": senal["id"] in del_libro["nuevas"],
            }
            for senal in del_libro["provocadas"]
        ]
    if del_libro["recibidas"]:
        salida["le_afecta"] = [
            {
                "que": senal["tipo"],
                "de": nombres(senal["de"]),
                "motivos": [{"motivo": cosa["texto"], "escenas": cosa["escenas"]} for cosa in senal["cosas"]],
            }
            for senal in del_libro["recibidas"]
        ]
    return salida


# Las pistas: avisos baratos, sin IA, de lo que el núcleo no puede ver, porque lo que no se anota no se comprueba.


VAN_EN_EL_PLAN = (
    APORTADO | ESCENARIO
)  # el dato que cuenta una parte, el encabezado de una escena: no se anotan en el texto


def pistas(nucleo, ident, prosa, origen):
    escena = nucleo.historia.escenas[ident]
    limpia = anotaciones.limpiar(prosa)
    nombrados = [personaje for personaje in nucleo.historia.personajes if _veces(personaje, limpia)]
    salida = _sin_anotar(escena, nucleo.historia.genero)
    if escena.presentes:
        salida += _presentes_que_no_cuadran(nucleo, ident, limpia)
    elif nombrados:
        salida.append(f"El texto nombra a {', '.join(nombrados)}; anota quién está con «presentes».")
    en_teoria = [
        hecho.texto for verbo, _, hecho in escena.lineas if hecho.linea not in origen and verbo not in VAN_EN_EL_PLAN
    ]
    if en_teoria:
        salida.append(
            f"Afirmado en la teoría y no en el texto: {'; '.join(en_teoria)}. Pásalo al texto, pegado a la frase que "
            "lo cuenta, o déjalo como «debe»."
        )
    return salida


def _veces(nombre, donde):
    return len(re.findall(rf"(?<!\w){re.escape(nombre)}(?!\w)", donde))


def _sin_anotar(escena, genero):
    esencial = {
        "cuando": escena.cuando or escena.sin_anio or escena.dia or escena.tras,
        "en": escena.lugar,
        "presentes": escena.presentes,
    }
    falta = [palabra for palabra, anotado in esencial.items() if not anotado and genero.admite(palabra)]
    if not falta:
        return []
    return [f"Sin anotar: {', '.join(falta)}. Lo que no se anota, el núcleo no lo comprueba."]


def presencias(nucleo, ident, prosa):
    """(quién parece estar en la escena y no está entre los presentes, qué presentes no se nombran)."""
    escena, limpia = nucleo.historia.escenas[ident], anotaciones.limpiar(prosa)
    nombrados = [personaje for personaje in nucleo.historia.personajes if _veces(personaje, limpia)]
    # Solo cuenta la narración: en los diálogos se habla de quien no está. Y una sola mención suele ser eso.
    narra = dialogos.solo_la_accion(limpia) if nucleo.historia.genero.se_representa else texto.narracion(limpia)
    muertos = {personaje for personaje, edad, _, _ in nucleo.estado(ident) if edad.startswith("murió")}
    ausentes = [p for p in nombrados if p not in escena.presentes and p not in muertos and _veces(p, narra) >= 2]
    # En una fábula, Cigarra es «la cigarra»: para saber si alguien sale, las mayúsculas dan igual
    en_minusculas = limpia.lower()
    return ausentes, [p for p in dict.fromkeys(escena.presentes) if not _veces(p.lower(), en_minusculas)]


def _presentes_que_no_cuadran(nucleo, ident, prosa):
    ausentes, sin_nombrar = presencias(nucleo, ident, prosa)
    salida = []
    if ausentes:
        salida.append(
            f"La narración nombra varias veces a {', '.join(ausentes)}, que no está entre los presentes: "
            "si está en la escena, añádelo; si solo se habla de él, está bien."
        )
    if sin_nombrar:
        salida.append(f"{', '.join(sin_nombrar)} está entre los presentes, pero el texto no lo nombra.")
    return salida
