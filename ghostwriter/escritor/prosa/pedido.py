"""Lo que el modelo necesita para escribir una parte: qué quiere el autor, sus datos y qué dice esa parte."""

from __future__ import annotations

from ghostwriter.catalogo.configuracion import AUTOR
from ghostwriter.escritor import encargo
from ghostwriter.textos import los_datos

# Palabras que da de sí cada una de los datos: si se piden más, el modelo rellena con lo que se inventa. En voz alta caben más,
# porque también se le habla a quien escucha
DA_PARA, EN_VOZ_ALTA, AL_MENOS = 1.8, 3.5, 60
CON_TUS_PALABRAS = (
    "Sus datos son apuntes, no frases para copiar: cuéntalo con tus palabras, enlaza unas cosas con otras y ponlas en el orden "
    "que mejor se lea."
)


def pedido(historia, ghost, escena, estado, palabras):
    datos, orden = historia.escenas[escena], list(historia.escenas)
    decir, clase = historia.genero.decir, historia.genero.configuracion().es
    lineas = [f"{clase[0].upper()}{clase[1:]}: «{historia.titulo}»."]
    if quiere := encargo.comentarios(ghost).get("idea"):
        lineas.append(f"Lo que quiere el autor: {quiere}")
    if historia.tesis:
        lineas.append(f"Lo que defiende: {historia.tesis}")
    if historia.aportado:
        lineas += [
            "",
            "SUS DATOS (lo único que puedes dar por cierto):",
            *(f"- {dato}" for dato, _ in historia.aportado),
        ]
    if len(orden) > 1:
        lineas += ["", decir("Sus escenas:")]
        for n, otra in enumerate(historia.escenas.values(), 1):
            lineas.append(
                f"{n}. {otra.titulo}" + ("   ← " + decir("la escena que escribes ahora") if otra is datos else "")
            )
        lineas += ["", decir(f"La escena {orden.index(escena) + 1}: «{datos.titulo}».")]
    if que_pasa := encargo.bloque(ghost, escena).get("que_pasa"):
        lineas.append(f"Lo que dice: {que_pasa}")
    if estado.get("anterior"):
        anterior = estado["anterior"]
        lineas += ["", decir(f"Así acaba la escena anterior («{anterior['titulo']}»):"), anterior["final"]]
    cuantas = _las_que_dan_sus_datos(historia, palabras)
    lineas += [
        "",
        *([CON_TUS_PALABRAS] if historia.aportado else []),
        decir(
            f"Escribe la escena entera, de unas {cuantas} palabras. Cada cosa, una sola vez: cuando esté dicho todo, para."
        ),
    ]
    return "\n".join(lineas)


def _las_que_dan_sus_datos(historia, palabras):
    """En una noticia o una carta todo sale del autor: con tres datos, es corta. Si él pide un largo, es ese."""
    largo = historia.genero.configuracion().valores.get("palabras")
    if largo and largo.de == AUTOR or not los_datos.sale_todo_del_autor(historia.genero):
        return palabras
    hay = sum(len(dato.split()) for dato, _ in historia.aportado)
    da_para = EN_VOZ_ALTA if historia.genero.se_oye else DA_PARA
    return min(palabras, max(AL_MENOS, round(hay * da_para / 10) * 10))
