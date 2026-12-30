"""Las objeciones a un texto ya escrito, y cómo pasan a su .ghost las que el autor quiere contestar."""

from __future__ import annotations

import hashlib

from ghostwriter.escritor.adversario import Adversario, busqueda
from ghostwriter.fuentes import notas
from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.argumentos import TESIS
from ghostwriter.manuscrito import anotaciones
from ghostwriter.nucleo import cumplimiento
from ghostwriter.taller import edicion

DEL_AUTOR = "lo que has dicho tú"  # de dónde salen las pruebas de un artículo: no tiene documentos


def discutir(historia, prosas, carpeta, modelo, decir, ya_vistas=()):
    """{"huella", "objeciones", "tesis"}: lo que se le puede responder al texto, y cómo tendría que decir lo que defiende para que
    aguante. Si aún no hay texto, se discuten las ideas. `ya_vistas`: las que el autor ha dicho que no hace falta contestar."""
    pruebas = _pruebas(historia)
    if historia.fuentes:
        decir("Busco en tus documentos lo que no te da la razón…")
        pruebas += busqueda.en_contra(historia, carpeta, pruebas, modelo, decir)
    adversario = Adversario(modelo, pruebas, decir)
    halladas = adversario.contra_un_texto(historia, prosas) if prosas else adversario.contra_un_plan(historia)
    vistas = [*ya_vistas, *(suya.texto for suya in historia.objeciones.values())]
    quedan = [una for una in halladas if not any(adversario.dicen_lo_mismo(una.texto, otra) for otra in vistas)]
    return {
        "huella": huella(prosas),
        "objeciones": [_para_guardar(una, pruebas) for una in quedan],
        "tesis": adversario.tesis_que_aguanta(historia.tesis, quedan),
    }


def huella(prosas):
    """Cambia si cambia el texto: lo que se dijo de otro ya no vale."""
    limpias = "\n".join(" ".join(anotaciones.limpiar(prosa).split()) for prosa in prosas.values())
    return hashlib.sha1(limpias.encode()).hexdigest()[:10]


def _pruebas(historia):
    if historia.fuentes:
        return [{"fuente": nota.fuente, "texto": nota.texto} for nota in historia.notas.values()]
    return [{"fuente": DEL_AUTOR, "texto": dato} for dato, _ in historia.aportado]


def _para_guardar(una, pruebas):
    return {
        "id": hashlib.sha1(una.texto.encode()).hexdigest()[:8],
        "escena": una.contra.escena,
        "cita": ""
        if una.contra.contra == TESIS and not una.contra.cita
        else una.contra.texto,  # en blanco: lo que defiende
        "contra": una.contra.contra,
        "por_donde": una.por_donde,
        "objecion": una.texto,
        "pruebas": [pruebas[n - 1] for n in una.pruebas],
    }


# Las que el autor quiere contestar


def con_objeciones(ghost, elegidas):
    """El .ghost, con esas objeciones, las notas que les faltan y qué parte contesta a cada una."""
    historia, lineas = lectura.leer(ghost), ghost.splitlines()
    nombres, de_nota = {*historia.objeciones, TESIS}, {nota.texto: nombre for nombre, nota in historia.notas.items()}
    fichas = []
    for una in elegidas:
        suyas = []
        for prueba in una["pruebas"]:
            if prueba["fuente"] not in historia.fuentes:
                continue  # un dato del autor ya está en su sitio
            if prueba["texto"] not in de_nota:
                nombre = notas.nombre(prueba["fuente"], de_nota.values())
                de_nota[prueba["texto"]] = nombre
                fichas.append(notas.linea(nombre, prueba))
            suyas.append(de_nota[prueba["texto"]])
        nombre = notas.clave(una["objecion"], nombres, "objecion")
        nombres.add(nombre)
        contra = una["contra"] if una["contra"] in historia.ideas else TESIS
        con = f" con {' '.join(suyas)}" if suyas else ""
        fichas.append(f'objecion {nombre} a {contra} "{sintaxis.limpio(una["objecion"])}"{con}')
        if historia.escenas:
            donde = una["escena"] if una["escena"] in historia.escenas else list(historia.escenas)[-1]
            edicion.anadir(lineas, donde, [f"debe contesta {nombre}"])
    edicion.anadir(lineas, None, fichas)
    return "\n".join(lineas).rstrip() + "\n"


def con_tesis(ghost, tesis):
    """El .ghost, defendiendo eso."""
    historia, lineas = lectura.leer(ghost), ghost.splitlines()
    nueva = f'tesis "{sintaxis.limpio(str(tesis))}"'
    puesta = [n for n, linea in enumerate(lineas) if linea.split()[:1] == ["tesis"]]
    if historia.tesis and puesta:
        lineas[puesta[0]] = nueva
    else:
        edicion.anadir(lineas, None, [nueva])
    return "\n".join(lineas).rstrip() + "\n"


def por_contestar(historia, prosas):
    """{parte ya escrita: [las objeciones que tiene que contestar y no contesta]}."""
    salida = {}
    for parte in historia.escenas.values():
        faltan = [
            piezas[1] for piezas, _ in parte.debe
            if piezas[0] == "contesta" and not cumplimiento.cumplido(piezas, parte.lineas, historia.ideas)
        ]  # fmt: skip
        if faltan and parte.id in prosas:
            salida[parte.id] = faltan
    return salida
