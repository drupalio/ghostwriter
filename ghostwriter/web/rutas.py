"""Qué hace cada dirección de la app.

Aquí no hay lógica: cada ruta llama a un servicio del taller. Para añadir una, escribe el método en su servicio y
apúntalo en `consultas` (GET, solo mira) o en `acciones` (POST, cambia algo).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ghostwriter.grafo.formatos import EXTENSION
from ghostwriter.manuscrito.epub import EPUB

WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TIPO_DE_FORMATO = {"json": "application/json", "jsonld": "application/ld+json", "graphml": "application/xml"}


@dataclass
class Descarga:
    """Una respuesta que el navegador guarda como archivo."""

    datos: bytes | str
    tipo: str
    nombre: str
    cabeceras: dict = field(default_factory=dict)


def consultas(taller, por_pasos):
    """{dirección: función que recibe los parámetros de la dirección}."""

    def word(pide):
        return Descarga(taller.historias.a_word(pide), WORD, Path(pide["archivo"]).stem + ".docx")

    def epub(pide):
        datos, faltan = taller.historias.a_epub(pide)
        return Descarga(datos, EPUB, Path(pide["archivo"]).stem + ".epub", {"X-Imagenes-Fuera": str(faltan)})

    def grafo_exportar(pide):
        formato = pide.get("formato", "")
        nombre = (
            f"{Path(pide.get('archivo', '')).stem}-{pide.get('vista') or 'historia'}.{EXTENSION.get(formato, 'txt')}"
        )
        return Descarga(taller.grafos.exportar(pide), TIPO_DE_FORMATO.get(formato, "text/plain"), nombre)

    return {
        "/api/archivos": lambda pide: taller.archivos(),
        "/api/historia": lambda pide: taller.historias.ver(pide["archivo"]),
        "/api/estado": lambda pide: taller.historias.estado(pide["archivo"], pide["escena"]),
        "/api/editor": lambda pide: taller.editor.abrir(pide["archivo"]),
        "/api/senales": lambda pide: taller.senales.de_libro(pide["archivo"]),
        "/api/respuesta": lambda pide: taller.preguntas.actual or {},
        "/api/versiones": lambda pide: taller.versionado.lista(pide["archivo"]),
        "/api/comparar": lambda pide: taller.versionado.comparar(pide["archivo"], pide["viejo"], pide.get("nuevo")),
        "/api/fuente": taller.fuentes.leer,
        "/api/flujo": lambda pide: taller.flujos.ver(pide["archivo"]),
        "/api/caminos": lambda pide: taller.flujos.caminos(pide["archivo"], pide["escena"]),
        "/api/escritura": lambda pide: por_pasos.ver(pide["archivo"]),
        "/api/evaluaciones": lambda pide: taller.evaluaciones.lista(pide["archivo"]),
        "/api/evaluacion": lambda pide: taller.evaluaciones.ver(pide["archivo"], pide["sesion"]),
        "/api/posibles": lambda pide: taller.evaluaciones.que_podria_venir(pide["archivo"], pide["escena"]),
        "/api/arranques": lambda pide: taller.evaluaciones.arranques(pide["archivo"], pide["escena"]),
        "/api/modelos": lambda pide: taller.modelos.ver(),
        "/api/grafo": taller.grafos.ver,
        "/api/grafo_buscar": taller.grafos.buscar,
        "/api/grafo_exportar": grafo_exportar,
        "/api/word": word,
        "/api/epub": epub,
    }


def acciones(taller, por_pasos):
    """{dirección: función que recibe el JSON de la petición}."""

    def descartar_idea(pide):
        taller.ideas.descartar(pide)
        return taller.historias.ver(pide["archivo"])

    def recuperar(pide):
        return {"archivo": taller.versionado.recuperar(pide), **taller.archivos()}

    return {
        # escribir
        "/api/encargo": taller.encargos.proponer,
        "/api/crear": taller.historias.crear,
        "/api/cambiar": taller.cambios.cambiar,
        "/api/como": taller.historias.cambiar_como,
        "/api/ensayar": taller.cambios.ensayar,
        "/api/comprobar": taller.editor.comprobar,
        "/api/estado_en": taller.editor.estado_en,
        "/api/analizar": taller.analisis.ver,
        "/api/rimas": taller.analisis.rimas,
        "/api/guardar": taller.editor.guardar,
        "/api/imagen": taller.carpeta.guardar_imagen,
        "/api/fuente_nueva": taller.fuentes.anadir,
        "/api/nota_nueva": taller.fuentes.copiar,
        "/api/idea": taller.fuentes.apuntar_idea,
        "/api/tesis": taller.fuentes.cambiar_tesis,
        "/api/fuente_como": taller.fuentes.citar_como,
        "/api/fuente_quitar": taller.fuentes.quitar,
        "/api/publicable": lambda pide: {"texto": taller.historias.publicable(pide)[1]},
        "/api/abrir_word": taller.word.abrir,
        "/api/camino": taller.flujos.seguir,
        # sagas
        "/api/nueva_saga": taller.pantalla_saga.crear,
        "/api/cambiar_saga": taller.pantalla_saga.cambiar,
        "/api/visto": taller.senales.dar_por_visto,
        # IA local
        "/api/proponer": taller.lecturas.proponer,
        "/api/releer": taller.lecturas.releer,
        "/api/relacionar": taller.lecturas.relacionar,
        "/api/emociones": taller.lecturas.emociones,
        "/api/trama": taller.lecturas.trama,
        "/api/futuros": taller.ideas.buscar,
        "/api/descartar": descartar_idea,
        "/api/revisar": taller.revisiones.revisar,
        "/api/descartar_nota": taller.revisiones.descartar,
        "/api/preguntar": taller.preguntas.preguntar,
        "/api/parar_pregunta": taller.preguntas.parar,
        "/api/abrir_ollama": taller.modelos.abrir_ollama,
        "/api/descargar_modelo": taller.modelos.descargar,
        "/api/parar_descarga": taller.modelos.parar,
        # la IA escribe y el autor aprueba
        "/api/escribir": por_pasos.hacer,
        # el evaluador
        "/api/evaluar": taller.evaluaciones.evaluar,
        "/api/decidir": taller.evaluaciones.decidir,
        "/api/borrar_evaluacion": taller.evaluaciones.borrar,
        # versiones
        "/api/version": taller.versionado.guardar,
        "/api/volver": taller.versionado.volver,
        "/api/borrador": taller.versionado.borrador,
        "/api/copia": taller.versionado.elegir_copia,
        "/api/copiar": taller.versionado.copiar,
        "/api/recuperables": taller.versionado.recuperables,
        "/api/recuperar": recuperar,
        "/api/instalar_git": taller.versionado.instalar_git,
    }
