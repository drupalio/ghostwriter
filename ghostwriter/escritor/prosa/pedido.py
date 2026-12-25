"""Lo que el modelo necesita para escribir una parte: qué quiere el autor, sus datos y qué dice esa parte."""

from __future__ import annotations

from ghostwriter.catalogo.configuracion import AUTOR
from ghostwriter.escritor import encargo
from ghostwriter.manuscrito import prosa
from ghostwriter.textos import los_datos

# Palabras que da de sí cada una de los datos: si se piden más, el modelo rellena con lo que se inventa. En voz alta caben más,
# porque también se le habla a quien escucha
DA_PARA, EN_VOZ_ALTA, EXPLICANDO, AL_MENOS = 1.8, 3.5, 4, 60
CON_TUS_PALABRAS = (
    "Sus datos son apuntes, no frases para copiar: cuéntalo con tus palabras, enlaza unas cosas con otras y ponlas en el orden "
    "que mejor se lea."
)
LO_DE_LAS_DEMAS = "Lo que toca en otras escenas ya se cuenta allí: no lo adelantes ni lo repitas."
HABLA_EL = (
    "Lo firma el autor y habla de lo suyo: escríbelo en primera persona, como él («{suyo}»). Si no lo ha contado, no digas qué "
    "le pasó, qué siente ni qué hace."
)


def pedido(historia, ghost, escena, estado, palabras):
    datos, orden = historia.escenas[escena], list(historia.escenas)
    decir, clase = historia.genero.decir, historia.genero.configuracion().es
    lineas = [f"{clase[0].upper()}{clase[1:]}: «{historia.titulo}»."]
    # Con la idea entera delante, o con el final de la parte anterior, cuenta también lo de las demás
    repartidos = any(hecho.escena for _, hecho in historia.aportado)
    explica = not los_datos.sale_todo_del_autor(historia.genero)
    quiere = encargo.comentarios(ghost).get("idea")
    if quiere and repartidos and explica:  # de qué va: lo demás son sus datos, cada uno en su parte
        quiere = prosa.frases(quiere)[0]
    if quiere and (explica or not repartidos):
        lineas.append(f"Lo que quiere el autor: {quiere}")
    if historia.tesis:
        lineas.append(f"Lo que defiende: {historia.tesis}")
    if historia.vida:
        lineas.append(f"Es la vida de {_quien(historia.vida)}.")
    suyos = _sus_datos(historia, escena)
    if suyos:
        lineas += ["", "SUS DATOS (lo único que puedes dar por cierto):", *(f"- {dato}" for dato in suyos)]
    if len(orden) > 1:
        lineas += ["", decir("Sus escenas:")]
        for n, otra in enumerate(historia.escenas.values(), 1):
            lineas.append(
                f"{n}. {otra.titulo}" + ("   ← " + decir("la escena que escribes ahora") if otra is datos else "")
            )
        lineas += ["", decir(f"La escena {orden.index(escena) + 1}: «{datos.titulo}».")]
    if que_pasa := encargo.bloque(ghost, escena).get("que_pasa"):
        lineas.append(f"Lo que dice: {que_pasa}")
    if explica and (antes := _ya_dicho(historia, ghost, orden[: orden.index(escena)])):
        lineas += ["", "Antes ya se ha dicho esto, y no se repite:", *(f"- {uno}" for uno in antes)]
    elif estado.get("anterior") and not repartidos:
        anterior = estado["anterior"]
        lineas += ["", decir(f"Así acaba la escena anterior («{anterior['titulo']}»):"), anterior["final"]]
    cuantas = _las_que_dan_sus_datos(historia, suyos, palabras)
    lineas += [
        "",
        *([CON_TUS_PALABRAS] if suyos else []),
        *([HABLA_EL.format(suyo=suyo)] if explica and (suyo := los_datos.como_habla(historia)) else []),
        *([decir(LO_DE_LAS_DEMAS)] if len(suyos) < len(historia.aportado) else []),
        decir(
            f"Escribe la escena entera, de unas {cuantas} palabras. Cada cosa, una sola vez: cuando esté dicho todo, para."
        ),
    ]
    return "\n".join(lineas)


def _ya_dicho(historia, ghost, antes):
    """Lo que cuentan las partes de antes. Con el final de la anterior delante, el modelo la vuelve a escribir."""
    dicen = [encargo.bloque(ghost, parte).get("que_pasa") for parte in antes]
    return [f"{historia.escenas[parte].titulo}: {dice}" for parte, dice in zip(antes, dicen) if dice]


def _sus_datos(historia, escena):
    """Los que son para esa parte: los de todo el texto y los que van dentro de ella."""
    suyos = [dato for dato, hecho in historia.aportado if hecho.escena in (None, escena)]
    return [dato for dato in suyos if not dato.startswith(los_datos.DE_QUE_VA)]


def _quien(vida):
    nacio = [f"que nació en {vida.nace[0].year}"] if vida.nace and vida.nace[0].year == vida.nace[1].year else []
    return ", ".join([vida.quien, *nacio])


def _las_que_dan_sus_datos(historia, datos, palabras):
    """En una noticia o una carta todo sale del autor: con tres datos, es corta. Si él pide un largo, es ese."""
    largo = historia.genero.configuracion().valores.get("palabras")
    explica = not los_datos.sale_todo_del_autor(historia.genero)
    if largo and largo.de == AUTOR or explica and not datos:
        return palabras
    hay = sum(len(dato.split()) for dato in datos)
    da_para = EXPLICANDO if explica else EN_VOZ_ALTA if historia.genero.se_oye else DA_PARA
    return min(palabras, max(AL_MENOS, round(hay * da_para / 10) * 10))
