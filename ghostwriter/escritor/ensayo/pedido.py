"""Lo que el modelo necesita para escribir una sección: qué defiende el texto, qué sostiene ella y con qué pruebas."""

from __future__ import annotations

from ghostwriter.escritor import encargo
from ghostwriter.escritor.ensayo.marcas import pruebas
from ghostwriter.fuentes.notas import con_quien_lo_dice, solo_lo_dice_alguien

DA_PARA = 80  # palabras que da de sí una prueba o una opinión: con más, el modelo repite lo mismo de otra manera
AL_MENOS = 150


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
    if lista:
        lineas += ["", "PRUEBAS (lo único que puedes dar por cierto):"]
        for n, nombre in enumerate(lista, 1):
            nota = historia.notas[nombre]
            de = historia.fuentes[nota.fuente].como_se_cita
            lineas.append(f"[{n}] «{nota.texto}» ({de})")
    if estado.get("anterior"):
        anterior = estado["anterior"]
        lineas += ["", f"Así acaba la sección anterior («{anterior['titulo']}»):", anterior["final"]]
    opiniones = sum(not idea.notas for idea in ideas)
    da_para = max(AL_MENOS, DA_PARA * (len(lista) + opiniones))
    lineas += [
        "",
        f"Escribe la sección entera, de unas {min(palabras, da_para)} palabras: un párrafo por cada cosa que tiene que "
        "quedar demostrada, y nada más. Cuando esté demostrada, para.",
    ]
    return "\n".join(lineas)


def _dicha(historia, idea):
    """La idea, con quién la dice si sus notas solo cuentan lo que dijo alguien: el modelo la copia casi igual."""
    suyas = [historia.notas[nota] for nota in idea.notas]
    if not suyas or not all(solo_lo_dice_alguien(nota.texto) for nota in suyas):
        return idea.texto
    return con_quien_lo_dice(idea.texto, [historia.fuentes[nota.fuente].como_se_cita for nota in suyas])
