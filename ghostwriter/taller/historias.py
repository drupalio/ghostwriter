"""Una historia entera, tal como la enseña la app."""

from __future__ import annotations

import re
from pathlib import Path

from ghostwriter.lenguaje import cantidades, generos, lectura, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, citas, importar, partes
from ghostwriter.saga.formato import EXTENSION
from ghostwriter.taller import como_se_escribe, ficha, fuentes, lista_de_avisos, organizador
from ghostwriter.textos import avisos as del_texto
from ghostwriter.textos import metrica, publicar
from ghostwriter.verso import formas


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
        suyos = del_texto.comprobar(historia, md, ruta.parent)
        avisos = lista_de_avisos.avisos(nucleo, frases_de, resueltos, perdidas, suyos)
        for aviso in avisos:
            aviso["motivo"] = historia.genero.decir(aviso["motivo"])
        return {
            "archivo": nombre,
            "genero": _genero(historia.genero),
            "como": como_se_escribe.ver(historia),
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
            **(fuentes.ver(historia, ruta.parent) if historia.genero.argumenta else {}),
            **(_en_verso(historia, md) if historia.genero.versifica else {}),
            "escenas": ficha.escenas(nucleo, prosa),
        }

    def genero(self, nombre):
        """El de una historia; si no se encuentra, el de siempre."""
        try:
            return lectura.genero_de(self.carpeta.ruta(nombre).read_text(encoding="utf-8"))
        except (ErrorGhost, OSError, ValueError, TypeError):
            return generos.NOVELA

    def estado(self, nombre, escena):
        nucleo = self.biblioteca.nucleo(self.biblioteca.todo(self.carpeta.ruta(nombre))[0])
        sintaxis.conocido(escena, nucleo.historia.escenas, "escena")
        return [
            {"personaje": p, "edad": e, "donde": d, "sabe": [nucleo.historia.secretos[s] for s in ss]}
            for p, e, d, ss in nucleo.estado(escena)
        ]

    def crear(self, pide):
        titulo = sintaxis.limpio(pide["titulo"])
        genero = generos.GENEROS[
            sintaxis.conocido(pide.get("genero") or generos.NOVELA.clave, generos.GENEROS, "género")
        ]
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
            leer = importar.poemas if genero.versifica else importar.importar
            capitulos = leer(pide["texto"]) if pide.get("texto", "").strip() else []
        prosa = partes.a_manuscrito(titulo, capitulos)
        if [t for _, t in partes.partir(prosa)] != [t.strip() for _, _, t in capitulos]:
            raise ErrorGhost("no he sabido partir ese texto en capítulos")
        if genero.versifica and not capitulos:  # el primer poema ya tiene su título y su forma: solo falta escribirlo
            capitulos = [("", titulo, "")]
        escenas = "".join(
            organizador.cabecera(
                i, sintaxis.limpio(t) or genero.decir(f"Escena {i}"), c, capitulos[i - 2][0] if i > 1 else None
            )
            for i, (c, t, _) in enumerate(capitulos, 1)
        )
        desde = f' desde "{origen.relative_to(ghost.parent).as_posix()}"' if origen else ""
        cabeza = "" if genero is generos.NOVELA else f"genero {genero.clave}\n"
        texto = f'{cabeza}historia "{titulo}"\nmanuscrito "{md.name}"{desde}\n{escenas}'
        for dimension, valor in {**pide.get("pide", {}), "forma": pide.get("forma")}.items():
            if valor:
                texto = como_se_escribe.cambiar(texto, {"dimension": dimension, "valor": valor})
        lectura.leer(texto)
        md.write_text(prosa, encoding="utf-8")
        ghost.write_text(texto, encoding="utf-8")
        self.historial.ha_cambiado(ghost.name)
        return self.ver(ghost.name)

    def cambiar_como(self, pide):
        """Otra clase de texto, u otra cosa pedida para él."""
        ruta = self.carpeta.ruta(pide["archivo"])
        antes = ruta.read_text(encoding="utf-8")
        self.historial.guardar(pide["archivo"], [(ruta, antes, como_se_escribe.cambiar(antes, pide))])
        return self.ver(pide["archivo"])

    def publicable(self, pide):
        """(la historia, lo que lee el lector en Markdown). `md`: el texto, si aún no se ha guardado."""
        ruta = self.carpeta.ruta(pide["archivo"])
        historia = lectura.leer(ruta.read_text(encoding="utf-8"))
        md = pide.get("md") or self.biblioteca.manuscrito(ruta, historia)[1]
        if not md or not anotaciones.limpiar(md).strip():
            raise ErrorGhost("esta historia no tiene manuscrito")
        return historia, publicar.publicable(historia, md, ruta.parent)

    def a_word(self, pide):
        return publicar.a_word(*self.publicable(pide))

    def a_epub(self, pide):
        """El libro electrónico. Devuelve (bytes, cuántas imágenes no se pudieron meter)."""
        historia, texto = self.publicable(pide)

        def imagen(src):  # las del Markdown viven en la carpeta «imagenes» de las historias
            src = re.sub(r"^(\./|/)", "", src)
            hay = self.carpeta.leer_imagen(src[len("imagenes/") :]) if src.startswith("imagenes/") else None
            return hay[0] if hay else None

        try:
            datos, faltan = publicar.a_epub(historia, texto, pide.get("autor", ""), imagen)
        except ValueError as e:
            raise ErrorGhost(str(e)) from None
        return datos, len(faltan)


def _en_verso(historia, md):
    """Los poemas medidos y las formas que puede tener uno: las de siempre y las del autor."""
    todas = {**formas.FORMAS, **historia.formas}
    return {
        "poemas": metrica.verso_a_verso(historia, md),
        "formas": [
            {"clave": clave, "nombre": forma.nombre, "dice": forma.dice or forma.patron}
            for clave, forma in todas.items()
        ],
    }


def _se_parece(genero):
    return {
        "novela": genero.cuenta,
        "narrado": genero.cuenta and not genero.se_representa,  # con rayas de diálogo
        "ensayo": genero.argumenta,
        "poema": genero.versifica,
        "prosa": genero.informa,
        "por-partes": not genero.de_una_pieza,
    }


def _genero(genero):
    """Cómo se llaman las cosas en este género, para la pantalla."""
    una, varias = genero.parte
    return {
        "clave": genero.clave,
        "nombre": genero.nombre,
        # en qué entrada de una tabla de la página mirar, por orden: lo que valga para una novela vale para un relato
        "familia": [*genero.linaje, *(como for como, lo_es in _se_parece(genero).items() if lo_es)],
        "parte": una,
        "partes": varias,
        "masculino": generos.AL_MASCULINO if genero.masculino else None,
        "cuenta": genero.cuenta,
        "argumenta": genero.argumenta,
        "defiende": genero.defiende,
        "versifica": genero.versifica,
        "por_minuto": cantidades.en_un_minuto(genero),  # palabras: para decir cuánto dura
    }
