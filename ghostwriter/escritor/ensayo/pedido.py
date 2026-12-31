"""Lo que el modelo necesita para escribir una sección: qué defiende el texto, qué sostiene ella y con qué pruebas."""

from __future__ import annotations

from ghostwriter.escritor import encargo
from ghostwriter.escritor.ensayo.marcas import pruebas
from ghostwriter.fuentes.notas import con_quien_lo_dice, de_quien, solo_lo_dice_alguien

DA_PARA = 80  # palabras que da de sí una prueba o una opinión: con más, el modelo repite lo mismo de otra manera
AL_MENOS = 150
LE_VAN_A_RESPONDER = (
    "Alguien le va a responder esto. Dilo con tus palabras y con su mejor razón, sin ridiculizarlo, como algo que dicen otros («Se dirá "
    "que…»), y contéstale con las pruebas. Si en algo tiene razón, reconócelo y di hasta dónde:"
)
CIERRA = (
    "Es la última sección, y cierra el texto. Di qué queda demostrado después de estas objeciones, para qué casos vale y qué queda sin "
    "resolver. No prometas más de lo demostrado, y no las vuelvas a contar una por una. Eres el autor: acabas del mismo lado que "
    "empezaste. Reconocer un límite no es darle la razón al otro, así que no digas como tuyo lo que dicen las objeciones:"
)


def pedido(historia, ghost, escena, estado, palabras):
    datos, orden = historia.escenas[escena], list(historia.escenas)
    ideas = [historia.ideas[piezas[1]] for piezas, _ in datos.debe if piezas[0] == "sostiene"]
    lista = pruebas(historia, escena)
    lineas = [f"El texto: «{historia.titulo}»."]
    if historia.tesis:
        lineas.append(f"Lo que defiende: {historia.tesis}")
    lineas += ["", "Sus secciones:"]
    capitulo = None
    for n, otra in enumerate(historia.escenas.values(), 1):
        if otra.capitulo != capitulo:
            capitulo = otra.capitulo
            lineas.append(f"Capítulo «{capitulo}»")
        lineas.append(f"{n}. {otra.titulo}" + ("   ← la que escribes ahora" if otra.id == escena else ""))
    del_capitulo = f", del capítulo «{datos.capitulo}»" if datos.capitulo else ""
    lineas += ["", f"La sección {orden.index(escena) + 1}: «{datos.titulo}»{del_capitulo}."]
    if que_pasa := encargo.bloque(ghost, escena).get("que_pasa"):
        lineas.append(f"Lo que explica: {que_pasa}")
    if ideas:
        lineas.append("Tiene que quedar demostrado:")
        for idea in ideas:
            suyas = [f"[{lista.index(nota) + 1}]" for nota in idea.notas]
            apoyo = f"con {' '.join(suyas)}" if suyas else "es una opinión: preséntala como opinión"
            lineas.append(f"- {_dicha(historia, idea)} ({apoyo})")
    objeciones = [historia.objeciones[piezas[1]] for piezas, _ in datos.debe if piezas[0] == "contesta"]
    if objeciones:
        lineas.append(LE_VAN_A_RESPONDER)
        for una in objeciones:
            suyas = " ".join(f"[{lista.index(nota) + 1}]" for nota in una.notas)
            lineas.append(f"- {una.texto}" + (f" (con {suyas})" if suyas else ""))
    if lista:
        lineas += ["", "PRUEBAS (lo único que puedes dar por cierto):"]
        for n, nombre in enumerate(lista, 1):
            nota = historia.notas[nombre]
            de = historia.fuentes[nota.fuente].como_se_cita
            quien = f"lo dice {nota.quien}, en " if nota.quien else ""
            lineas.append(f"[{n}] «{nota.texto}» ({quien}{de})")
    if estado.get("anterior"):
        anterior = estado["anterior"]
        lineas += ["", f"Así acaba la sección anterior («{anterior['titulo']}»):", anterior["final"]]
    if historia.objeciones and escena == orden[-1]:
        lineas += ["", CIERRA, *_lo_que_se_ha_contestado(historia)]
    opiniones = sum(not idea.notas for idea in ideas) + len(objeciones)
    da_para = max(AL_MENOS, DA_PARA * (len(lista) + opiniones))
    lineas += [
        "",
        f"Escribe la sección entera, de unas {min(palabras, da_para)} palabras: un párrafo por cada cosa que tiene que "
        "quedar demostrada, y nada más. Cuando esté demostrada, para.",
    ]
    return "\n".join(lineas)


def _lo_que_se_ha_contestado(historia):
    donde = {piezas[1]: n for n, parte in enumerate(historia.escenas.values(), 1) for piezas, _ in parte.debe
             if piezas[0] == "contesta"}  # fmt: skip
    return [
        f"- {una.texto}" + (f" (se contesta en la sección {donde[nombre]})" if nombre in donde else "")
        for nombre, una in historia.objeciones.items()
    ]


def _dicha(historia, idea):
    """La idea, con quién la dice si sus notas solo cuentan lo que dijo alguien: el modelo la copia casi igual."""
    suyas = [historia.notas[nota] for nota in idea.notas]
    if not suyas or not all(solo_lo_dice_alguien(nota.texto) for nota in suyas):
        return idea.texto
    return con_quien_lo_dice(idea.texto, [de_quien(nota, historia.fuentes) for nota in suyas])
