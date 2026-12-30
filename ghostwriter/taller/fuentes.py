"""Lo que sostiene un ensayo: sus documentos, las notas copiadas de ellos, las ideas y la tesis."""

from __future__ import annotations

import base64
import re
from pathlib import Path

from ghostwriter.fuentes import documentos, literal, notas
from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.argumentos import TESIS
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.taller import edicion

CARPETA = "fuentes"  # junto a la historia
MAXIMO = 60_000_000  # bytes de un documento


class Fuentes:
    """Los documentos de un ensayo, lo que se copia de ellos y lo que se quiere demostrar."""

    def __init__(self, carpeta, historial, historias):
        self.carpeta, self.historial, self.historias = carpeta, historial, historias

    def anadir(self, pide):
        """Copia un documento junto a la historia y lo declara como fuente. `datos`: el archivo, en base64."""
        ruta, historia = self._abrir(pide)
        archivo = Path(pide["nombre"]).name
        if Path(archivo).suffix.lower() not in documentos.LECTORES:
            raise ErrorGhost(f"no sé leer {archivo}: tiene que ser {documentos.EN_PALABRAS}")
        datos = base64.b64decode(pide["datos"])
        if len(datos) > MAXIMO:
            raise ErrorGhost(f"{archivo} pesa más de {MAXIMO // 1_000_000} MB")
        destino, nuevo = _guardar(ruta.parent / CARPETA, archivo, datos)
        try:
            documentos.leer_ruta(destino)
        except ErrorGhost:
            if nuevo:
                destino.unlink()  # lo acabamos de poner aquí nosotros, y no sirve
            raise
        relativa = destino.relative_to(ruta.parent).as_posix()
        if any(fuente.archivo == relativa for fuente in historia.fuentes.values()):
            raise ErrorGhost(f"{archivo} ya está entre las fuentes")
        clave = notas.clave(Path(archivo).stem, historia.fuentes)
        referencia = sintaxis.limpio(pide.get("referencia") or "") or Path(archivo).stem
        return self._anotar(pide, ruta, [f'fuente {clave} "{relativa}" "{referencia}"'])

    def leer(self, pide):
        """Lo que dice un documento, página a página, en trozos: los que ya son una nota llevan su nombre."""
        ruta, historia = self._abrir(pide)
        nombre = sintaxis.conocido(pide["fuente"], historia.fuentes, "fuente")
        documento = documentos.leer(ruta.parent, historia.fuentes[nombre].archivo)
        return {
            "fuente": nombre,
            "paginas": _en_trozos(
                documento, {n: nota.texto for n, nota in historia.notas.items() if nota.fuente == nombre}
            ),
            "con_paginas": documento.con_paginas,
        }

    def copiar(self, pide):
        """Una frase del documento, elegida por el autor, pasa a ser una nota."""
        ruta, historia = self._abrir(pide)
        fuente, texto = pide["fuente"], notas.limpia(pide["texto"])
        sintaxis.conocido(fuente, historia.fuentes, "fuente")
        if len(texto.split()) < 3:
            raise ErrorGhost("selecciona al menos unas palabras del documento")
        if literal.buscar(texto, documentos.leer(ruta.parent, historia.fuentes[fuente].archivo)) is None:
            raise ErrorGhost("eso no está en el documento tal cual")
        if any(nota.fuente == fuente and nota.texto == texto for nota in historia.notas.values()):
            raise ErrorGhost("esa frase ya está entre las notas")
        return self._anotar(pide, ruta, [f'nota {notas.nombre(fuente, historia.notas)} de {fuente} "{texto}"'])

    def citar_como(self, pide):
        """Cómo sale un documento en las notas al pie y en la bibliografía."""
        ruta, historia = self._abrir(pide)
        nombre = sintaxis.conocido(pide["fuente"], historia.fuentes, "fuente")
        fuente = historia.fuentes[nombre]
        referencia = sintaxis.limpio(pide["referencia"]) or Path(fuente.archivo).stem
        return self._anotar(pide, ruta, [f'fuente {nombre} "{fuente.archivo}" "{referencia}"'], [fuente.hecho.linea])

    def cambiar_tesis(self, pide):
        """Lo que el texto defiende. En blanco, se quita."""
        ruta, historia = self._abrir(pide)
        nueva = sintaxis.limpio(pide["texto"])
        vieja = next((n for n, verbo in _ordenes(ruta) if verbo == ["tesis", historia.tesis]), None)
        return self._anotar(pide, ruta, [f'tesis "{nueva}"'] if nueva else [], [vieja] if vieja else [])

    def apuntar_idea(self, pide):
        """Una idea nueva, o los cambios de una que ya está (`idea`). `notas`: las que la sostienen; `propia`: si la dice
        el autor por su cuenta."""
        ruta, historia = self._abrir(pide)
        texto, suyas, vieja = sintaxis.limpio(pide["texto"]), pide.get("notas") or [], pide.get("idea")
        if not texto:
            raise ErrorGhost("escribe la idea en una frase")
        for nota in suyas:
            sintaxis.conocido(nota, historia.notas, "nota")
        if vieja:
            sintaxis.conocido(vieja, historia.ideas, "idea")
        nombre = vieja or notas.clave(texto, historia.ideas, "idea")
        apoyo = " con " + " ".join(suyas) if suyas else " propia" if pide.get("propia") else ""
        fuera = [historia.ideas[vieja].hecho.linea] if vieja else []
        return self._anotar(pide, ruta, [f'idea {nombre} "{texto}"{apoyo}'], fuera)

    def quitar(self, pide):
        """Quita un documento con sus notas (`fuente`), una nota (`nota`) o una idea (`idea`), si nada se apoya en ellos.
        El archivo del documento se queda en la carpeta."""
        ruta, historia = self._abrir(pide)
        completa, siguen = lectura.leer(self.historias.biblioteca.todo(ruta)[0]), []  # con lo que se cita en el texto
        if pide.get("idea"):
            sintaxis.conocido(pide["idea"], historia.ideas, "idea")
            de_la_idea = (["idea", pide["idea"]], ["debe", "sostiene", pide["idea"]])
            fuera = [n for n, piezas in _ordenes(ruta) if any(piezas[: len(de)] == de for de in de_la_idea)]
            for n, piezas in _ordenes(ruta):  # lo que se le objetaba a la idea se le sigue objetando a la tesis
                if piezas[:1] == ["objecion"] and piezas[3] == pide["idea"]:
                    fuera.append(n)
                    siguen.append(" ".join(map(sintaxis.entrecomillar, [*piezas[:3], TESIS, *piezas[4:]])))
        elif pide.get("nota"):
            sintaxis.conocido(pide["nota"], historia.notas, "nota")
            _exigir_que_sobren(completa, [pide["nota"]])
            fuera = [historia.notas[pide["nota"]].hecho.linea]
        else:
            fuente = sintaxis.conocido(pide["fuente"], historia.fuentes, "fuente")
            suyas = [nombre for nombre, nota in historia.notas.items() if nota.fuente == fuente]
            _exigir_que_sobren(completa, suyas)
            fuera = [historia.fuentes[fuente].hecho.linea, *(historia.notas[nota].hecho.linea for nota in suyas)]
        return self._anotar(pide, ruta, siguen, fuera)

    def _abrir(self, pide):
        ruta = self.carpeta.ruta(pide["archivo"])
        historia = lectura.leer(ruta.read_text(encoding="utf-8"))
        if not historia.genero.argumenta:
            raise ErrorGhost(f"en este género ({historia.genero.nombre.lower()}) no hay fuentes")
        return ruta, historia

    def _anotar(self, pide, ruta, lineas, fuera=()):
        """Añade esas fichas y quita las líneas `fuera`. Si viene una sola por otra, se queda en su sitio."""
        antes = ruta.read_text(encoding="utf-8")
        del_ghost = antes.splitlines()
        if len(lineas) == len(fuera) == 1:
            del_ghost[fuera[0] - 1] = lineas[0]
        else:
            del_ghost = [linea for n, linea in enumerate(del_ghost, 1) if n not in fuera]
            edicion.anadir(del_ghost, None, lineas)
        despues = "\n".join(del_ghost).rstrip() + "\n"
        lectura.leer(despues)
        self.historial.guardar(pide["archivo"], [(ruta, antes, despues)])
        return self.historias.ver(pide["archivo"])


def ver(historia, carpeta):
    """Las fuentes, las notas y las ideas de un ensayo, para la pantalla."""
    leidas = {nombre: _estado(carpeta, fuente) for nombre, fuente in historia.fuentes.items()}
    citadas = {
        nota for parte in historia.escenas.values() for v, args, _ in parte.lineas if v == "cita" for nota in args
    }
    return {
        "tesis": historia.tesis,
        "fuentes": [
            {
                "nombre": nombre,
                "archivo": fuente.archivo,
                "referencia": fuente.como_se_cita,
                "linea": fuente.hecho.linea,
                **{campo: valor for campo, valor in leidas[nombre].items() if campo != "documento"},
            }
            for nombre, fuente in historia.fuentes.items()
        ],
        "notas": [
            {
                "nombre": nombre,
                "fuente": nota.fuente,
                "texto": nota.texto,
                "linea": nota.hecho.linea,
                "pagina": _pagina(nota, leidas[nota.fuente].get("documento")),
                "citada": nombre in citadas,
            }
            for nombre, nota in historia.notas.items()
        ],
        "ideas": [
            {
                "nombre": nombre,
                "texto": idea.texto,
                "notas": idea.notas,
                "propia": idea.propia,
                "linea": idea.hecho.linea,
            }
            for nombre, idea in historia.ideas.items()
        ],
    }


def _en_trozos(documento, notas):
    """Cada página, partida en [{texto, nota}]. Si dos notas se pisan, manda la que empieza antes."""
    sitios = sorted((*sitio, nombre) for nombre, texto in notas.items() if (sitio := literal.tramo(texto, documento)))
    paginas, principio = [], 0
    for pagina in documento.texto.split(documentos.PAGINA):
        final, puesto, trozos = principio + len(pagina), principio, []
        for desde, hasta, nombre in sitios:
            desde, hasta = max(desde, puesto), min(hasta, final)
            if desde < hasta:
                trozos += [
                    {"texto": documento.texto[puesto:desde]},
                    {"texto": documento.texto[desde:hasta], "nota": nombre},
                ]
                puesto = hasta
        paginas.append([trozo for trozo in [*trozos, {"texto": documento.texto[puesto:final]}] if trozo["texto"]])
        principio = final + len(documentos.PAGINA)
    return paginas


def _ordenes(ruta):
    """(línea, sus piezas) de cada línea del .ghost."""
    for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
        yield n, [pieza for pieza, _ in sintaxis.trocear(linea)]


def _exigir_que_sobren(historia, nombres):
    """Una nota en la que se apoya algo no se puede quitar: antes hay que decidir qué pasa con eso."""
    for nombre in nombres:
        for idea in historia.ideas.values():
            if nombre in idea.notas:
                raise ErrorGhost(f"no se puede quitar: ahí se apoya la idea «{idea.texto}»")
        for objecion in historia.objeciones.values():
            if nombre in objecion.notas:
                raise ErrorGhost(f"no se puede quitar: ahí se apoya una objeción, «{objecion.texto}»")
        for escena in historia.escenas.values():
            if any(verbo == "cita" and nombre in args for verbo, args, _ in escena.lineas):
                raise ErrorGhost(f"no se puede quitar: se cita en la escena {escena.id}, «{escena.titulo}»")


def _estado(carpeta, fuente):
    try:
        documento = documentos.leer(carpeta, fuente.archivo)
    except (ErrorGhost, OSError) as e:
        return {"palabras": 0, "problema": str(e)}
    return {"palabras": len(documento.texto.split()), "problema": None, "documento": documento}


def _pagina(nota, documento):
    return literal.pagina(nota.texto, documento) if documento else None


def _guardar(carpeta, archivo, datos):
    """(dónde está el documento, si lo acabamos de escribir). Nunca pisa otro distinto con el mismo nombre."""
    carpeta.mkdir(exist_ok=True)
    limpio = re.sub(r'["\\/:\n\r\t]+', " ", archivo).strip()
    base, final = Path(limpio).stem, Path(limpio).suffix.lower()
    destino, n = carpeta / f"{base}{final}", 1
    while destino.exists():
        if destino.read_bytes() == datos:
            return destino, False
        n += 1
        destino = carpeta / f"{base} {n}{final}"
    destino.write_bytes(datos)
    return destino, True
