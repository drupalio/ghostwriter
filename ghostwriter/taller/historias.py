"""Una historia entera, tal como la enseña la app."""

from __future__ import annotations

import re
from pathlib import Path

from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, citas, epub, escribir_word, importar, partes
from ghostwriter.saga.formato import EXTENSION
from ghostwriter.taller import ficha, lista_de_avisos, organizador


class Historias:
    """Una historia entera, tal como la enseña la app."""

    def __init__(self, carpeta, historial, biblioteca, sagas, senales, pantalla_saga, word, versionado, ideas):
        self.carpeta, self.historial, self.biblioteca = carpeta, historial, biblioteca
        self.sagas, self.senales, self.pantalla_saga = sagas, senales, pantalla_saga
        self.word, self.versionado, self.ideas = word, versionado, ideas

    def ver(self, nombre):
        """Todo lo que la app necesita para enseñar una historia (o una saga)."""
        if str(nombre).endswith(EXTENSION):
            return self.pantalla_saga.ver(nombre)
        aviso_word = self.word.seguir(nombre)
        ruta = self.carpeta.ruta(nombre)
        texto, origen, md = self.biblioteca.todo(ruta)
        nucleo = self.biblioteca.nucleo(texto)
        historia = nucleo.libro  # las escenas del libro; los trasfondos solo cuentan para el núcleo
        prosa = dict(partes.partir(anotaciones.limpiar(md))) if md and historia.manuscrito else {}
        dentro = [k for k, ident in enumerate(nucleo.cronologia) if ident in historia.escenas]
        orden = [nucleo.cronologia[k] for k in dentro]
        resueltos = self.sagas.resueltos(nombre, texto, nucleo)
        hechos = ficha.hechos(texto, origen, historia)
        frases_de = {hecho["linea"]: hecho["frase"] for hecho in hechos}
        perdidas = [f for f in citas.citas_perdidas(historia, ruta.parent) if f.linea not in origen] if prosa else []
        avisos = lista_de_avisos.avisos(nucleo, frases_de, resueltos, perdidas)
        return {
            "archivo": nombre,
            "titulo": historia.titulo if historia.titulo != "Sin título" else Path(nombre).stem,
            "deshacer": bool(self.historial.previos(nombre)),
            "hechos": hechos,
            "avisos": avisos + self.pantalla_saga.avisos_en(nombre, frases_de),
            "senales": self.senales.de_libro(nombre),
            "versiones": self.versionado.resumen(nombre),
            "sagas": [
                {"archivo": saga, "libro": numero, "titulo": t, "resuelve": sum(x == t for x in resueltos.values())}
                for saga, numero, _, t in self.sagas.de_libro(nombre)
            ],
            "orden": orden,
            "momentos": [nucleo.momentos[k] for k in dentro] + nucleo.momentos[-1:],
            "futuros": self.ideas.de_historia(nombre, orden, prosa),
            "manuscrito": bool(self.biblioteca.manuscrito(ruta, historia)[0]),
            "origen": historia.origen,
            "word": aviso_word,
            **ficha.fichas(nucleo),
            "escenas": ficha.escenas(nucleo, prosa),
        }

    def estado(self, nombre, escena):
        nucleo = self.biblioteca.nucleo(self.biblioteca.todo(self.carpeta.ruta(nombre))[0])
        sintaxis.conocido(escena, nucleo.historia.escenas, "escena")
        return [
            {"personaje": p, "edad": e, "donde": d, "sabe": [nucleo.historia.secretos[s] for s in ss]}
            for p, e, d, ss in nucleo.estado(escena)
        ]

    def crear(self, pide):
        titulo = sintaxis.limpio(pide["titulo"])
        nombre = re.sub(r"[^\w-]+", "-", titulo.lower()).strip("-")
        if not nombre:
            raise ErrorGhost("la historia necesita un título")
        ghost, md = self.carpeta.raiz / f"{nombre}.ghost", self.carpeta.raiz / f"{nombre}.md"
        if ghost.exists() or md.exists():
            raise ErrorGhost(f"ya existe una historia llamada {nombre}")
        origen = self.carpeta.ruta(pide["word"], ".docx") if pide.get("word") else None
        if origen:
            try:
                capitulos = importar.desde_word(origen)[1]
            except ValueError as e:
                raise ErrorGhost(str(e)) from None
        else:
            capitulos = importar.importar(pide["texto"]) if pide.get("texto", "").strip() else []
        prosa = partes.a_manuscrito(titulo, capitulos)
        if [t for _, t in partes.partir(prosa)] != [t.strip() for _, _, t in capitulos]:
            raise ErrorGhost("no he sabido partir ese texto en capítulos")
        escenas = "".join(
            organizador.cabecera(i, sintaxis.limpio(t) or f"Escena {i}", c, capitulos[i - 2][0] if i > 1 else None)
            for i, (c, t, _) in enumerate(capitulos, 1)
        )
        desde = f' desde "{origen.relative_to(ghost.parent).as_posix()}"' if origen else ""
        texto = f'historia "{titulo}"\nmanuscrito "{md.name}"{desde}\n{escenas}'
        lectura.leer(texto)
        md.write_text(prosa, encoding="utf-8")
        ghost.write_text(texto, encoding="utf-8")
        self.historial.ha_cambiado(ghost.name)
        return self.ver(ghost.name)

    def a_word(self, nombre):
        ruta = self.carpeta.ruta(nombre)
        historia = lectura.leer(ruta.read_text(encoding="utf-8"))
        prosa = anotaciones.limpiar(self.biblioteca.manuscrito(ruta, historia)[1] or "")
        if not prosa:
            raise ErrorGhost("esta historia no tiene manuscrito")
        return escribir_word.a_word(prosa, historia.titulo)

    def a_epub(self, nombre, autor=""):
        """El libro electrónico. Devuelve (bytes, cuántas imágenes no se pudieron meter)."""
        ruta = self.carpeta.ruta(nombre)
        historia = lectura.leer(ruta.read_text(encoding="utf-8"))
        texto = self.biblioteca.manuscrito(ruta, historia)[1]
        if not texto or not anotaciones.limpiar(texto).strip():
            raise ErrorGhost("esta historia no tiene manuscrito")

        def imagen(src):  # las del Markdown viven en la carpeta «imagenes» de las historias
            src = re.sub(r"^(\./|/)", "", src)
            hay = self.carpeta.leer_imagen(src[len("imagenes/") :]) if src.startswith("imagenes/") else None
            return hay[0] if hay else None

        try:
            datos, faltan = epub.a_epub(texto, historia.titulo, autor, imagen)
        except ValueError as e:
            raise ErrorGhost(str(e)) from None
        return datos, len(faltan)
