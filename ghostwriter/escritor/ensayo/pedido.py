"""Lo que el modelo necesita para escribir una sección: qué defiende el texto, qué sostiene ella y con qué pruebas."""

from __future__ import annotations

from ghostwriter.escritor import encargo
from ghostwriter.escritor.ensayo.marcas import pruebas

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
    for n, otra in enumerate(historia.escenas.values(), 1):
        lineas.append(f"{n}. {otra.titulo}" + ("   ← la que escribes ahora" if otra.id == escena else ""))
    lineas += ["", f"La sección {orden.index(escena) + 1}: «{datos.titulo}»."]
    if que_pasa := encargo.bloque(ghost, escena).get("que_pasa"):
        lineas.append(f"Lo que explica: {que_pasa}")
    if ideas:
        lineas.append("Tiene que quedar demostrado:")
        for idea in ideas:
            suyas = [f"[{lista.index(nota) + 1}]" for nota in idea.notas]
            apoyo = f"con {' '.join(suyas)}" if suyas else "es una opinión: preséntala como opinión"
            lineas.append(f"- {idea.texto} ({apoyo})")
    if lista:
        lineas += ["", "PRUEBAS (lo único que puedes dar por cierto):"]
        for n, nombre in enumerate(lista, 1):
            nota = historia.notas[nombre]
            lineas.append(f"[{n}] «{nota.texto}» ({historia.fuentes[nota.fuente].como_se_cita})")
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
