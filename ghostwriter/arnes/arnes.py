"""El arnés: lo que usa un modelo para escribir una novela con Ghostwriter. Cada método público es una herramienta (sus
descripciones, en herramientas.py) y contesta un diccionario; lo que no se puede hacer es un ErrorGhost."""

from __future__ import annotations

import re
from functools import wraps
from pathlib import Path

from ghostwriter import disco
from ghostwriter.arnes import plan, respuestas, texto
from ghostwriter.arnes import proyecto as proyectos
from ghostwriter.arnes.libro import Libro, NoSeLee
from ghostwriter.arnes.proyecto import NOMBRE
from ghostwriter.grafo import para_ia
from ghostwriter.grafo.elementos import ErrorGrafo
from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones
from ghostwriter.manuscrito import prosa as leida
from ghostwriter.revision import imagenes
from ghostwriter.saga.formato import EXTENSION
from ghostwriter.taller.taller import Taller
from ghostwriter.textos import objetos

DOCUMENTOS = Path(__file__).resolve().parents[2]  # la raíz del proyecto: ahí están las guías


def _en_su_turno(metodo):
    """Para lo que usa Z3: si la app está abierta a la vez, de uno en uno."""

    @wraps(metodo)
    def hacer(self, *datos, **mas):
        with self.turno:
            return metodo(self, *datos, **mas)

    return hacer


class Arnes:
    def __init__(self, carpeta, taller=None):
        self.carpeta = Path(carpeta).resolve()
        self.taller = taller or Taller(self.carpeta)
        self.turno = self.taller.turno

    @_en_su_turno
    def libro(self, proyecto):
        """El proyecto, comprobado. `proyecto`: su nombre, o un Proyecto con cambios que aún no se han guardado."""
        if not isinstance(proyecto, proyectos.Proyecto):
            proyecto = self.abrir(proyecto)
        return Libro(self.taller, proyecto)

    def supuesto(self, proyecto, ghost, md):
        """El proyecto como si dijera eso. No guarda nada, y puede no existir todavía."""
        return proyectos.sitio(self.carpeta, proyecto)._replace(ghost=ghost, md=md)

    def existe(self, proyecto):
        return proyectos.sitio(self.carpeta, proyecto).ruta_ghost.is_file()

    def abrir(self, proyecto):
        return proyectos.abrir(self.carpeta, proyecto)

    # Empezar

    def guia(self):
        guia = (DOCUMENTOS / "ARNES.md").read_text(encoding="utf-8")
        readme = (DOCUMENTOS / "README.md").read_text(encoding="utf-8")
        lenguaje = re.search(r"(?ms)^## Lenguaje `\.ghost`.*?(?=^## Licencia)", readme)
        return {"guia": guia + ("\n" + lenguaje[0] if lenguaje else "")}

    def nuevo(self, proyecto, titulo):
        ruta_ghost, ruta_md = proyectos.rutas(self.carpeta, proyecto)
        if ruta_ghost.exists() or ruta_md.exists():
            raise ErrorGhost(f"ya existe el proyecto {proyecto}")
        titulo = " ".join(str(titulo).replace('"', "'").split()) or proyecto
        disco.escribir(ruta_ghost, f'historia "{titulo}"\nmanuscrito "{ruta_md.name}"\n')
        disco.escribir(ruta_md, f"# {titulo}\n")
        return {
            "proyecto": proyecto,
            "teoria": ruta_ghost.name,
            "texto": ruta_md.name,
            "siguiente": "Declara la teoría y el plan con «declarar». Lee antes la «guia».",
        }

    # Declarar y escribir

    def teoria(self, proyecto):
        return {"teoria": self.abrir(proyecto).ghost}

    @_en_su_turno
    def declarar(self, proyecto, teoria):
        """Sustituye la teoría y el plan. Si no se puede leer, o deja sin plan una escena ya escrita, no guarda nada."""
        actual = self.abrir(proyecto)
        nueva = plan.con_cabecera(teoria, actual.ghost, actual.ruta_md.name)
        try:
            historia = lectura.leer(nueva)
        except ErrorGhost as e:
            return {"aceptada": False, **respuestas.donde(str(e), nueva, "", {})}
        prosas = texto.partir(actual.md)
        sin_plan = [escena for escena in prosas if escena not in historia.escenas]
        if sin_plan:
            return {
                "aceptada": False,
                "error": "estas escenas ya tienen texto y el plan nuevo no las declara: "
                f"{', '.join(sin_plan)}. Mantenlas, o quita antes su texto con "
                "«escribir» y la prosa vacía.",
            }
        try:
            nueva, prosas, renumeradas = plan.renumerar(nueva, prosas, plan.titulos(actual.ghost))
        except ErrorGhost as e:
            return {"aceptada": False, "error": str(e)}
        cambiado = actual._replace(ghost=nueva, md=texto.montar(lectura.leer(nueva), prosas))
        try:
            self.libro(cambiado)
        except NoSeLee as e:
            return {"aceptada": False, **e.donde}
        self._guardar(actual, cambiado)
        return {"aceptada": True, **({"renumeradas": renumeradas} if renumeradas else {}), **self.comprobar(proyecto)}

    @_en_su_turno
    def escribir(self, proyecto, escena, prosa, ensayo=False):
        """Pone el texto de una escena. Si sus anotaciones no se pueden leer, no guarda nada. Si chocan con el resto,
        guarda y lo dice: hay que corregirlo. Con «ensayo», solo comprueba."""
        actual, escena, prosa = self.abrir(proyecto), str(escena), str(prosa).strip()
        historia = lectura.leer(actual.ghost)
        if escena in historia.trasfondos:
            raise ErrorGhost(f"«{escena}» es un trasfondo: pasó fuera de las páginas y no lleva texto")
        if escena not in historia.escenas:
            raise ErrorGhost(f"la escena {escena} no está en el plan: declárala antes con «declarar»")
        texto.exigir_sin_estructura(prosa)
        escritas = texto.partir(actual.md)
        texto.exigir_en_el_plan(escritas, historia)
        prosas = {**escritas, escena: prosa}
        if not prosa:
            del prosas[escena]
        cambiado = actual._replace(md=texto.montar(historia, prosas))
        try:
            libro = self.libro(cambiado)
        except NoSeLee as e:
            return {"guardado": False, **e.donde}
        if not ensayo:
            self._guardar(actual, cambiado)
        return {"guardado": not ensayo, **libro.tras_escribir(escena, prosa)}

    def deshacer(self, proyecto):
        archivo = self.abrir(proyecto).archivo
        if not self.taller.historial.previos(archivo):
            raise ErrorGhost("no hay nada que deshacer")
        self.taller.historial.deshacer(archivo)
        return {"deshecho": True, **self.comprobar(proyecto)}

    def _guardar(self, antes, ahora):
        cambios = [(antes.ruta_ghost, antes.ghost, ahora.ghost), (antes.ruta_md, antes.md, ahora.md)]
        self.taller.historial.guardar(antes.archivo, cambios)

    # Mirar cómo va

    @_en_su_turno
    def comprobar(self, proyecto):
        return self.libro(proyecto).informe()

    def leer(self, proyecto, escena=None, anotado=False):
        prosas = texto.partir(md := self.abrir(proyecto).md)
        if escena is None:
            return {"texto": md if anotado else anotaciones.limpiar(md)}
        prosa = self._prosa(prosas, str(escena))
        return {"escena": str(escena), "texto": prosa if anotado else anotaciones.limpiar(prosa).strip()}

    @_en_su_turno
    def estado(self, proyecto, escena, cuando=None):
        """Cómo está todo al empezar una escena y qué tiene que contar: lo que Lean llama el estado de la prueba.

        Una escena que aún no dice cuándo pasa no tiene edades ni saberes: se calcula como si fuera justo después de la
        última escrita, o en el momento «cuando» que se pida (para un salto atrás, o años después)."""
        escena, libro = str(escena), self.libro(proyecto)
        sintaxis.conocido(escena, libro.escenas, "escena")
        orden = list(libro.escenas)
        escritas = [ident for ident in orden[: orden.index(escena)] if ident in libro.prosas]
        anterior = escritas[-1] if escritas else None
        teoria, supuesto = self._con_fecha_supuesta(libro, escena, cuando, anterior)
        actual = libro.proyecto
        salida = self.taller.editor.estado_en(
            {"archivo": actual.archivo, "ghost": teoria, "md": actual.md, "escena": escena}
        )
        if supuesto:
            salida["supuesto"] = supuesto
        salida["plan"] = libro.plan(escena)
        salida["escrita"] = escena in libro.prosas
        if anterior:
            titulo, final = libro.historia.escenas[anterior].titulo, texto.final(libro.prosas[anterior])
            salida["anterior"] = {"escena": anterior, "titulo": titulo, "final": final}
            salida["cifras"] = leida.con_cifras(libro.prosas[ident] for ident in escritas)
            if libro.historia.genero.cuenta:
                salida["gastadas"] = imagenes.recordar(libro.gastadas(escena))
                salida["de_siempre"] = libro.de_siempre(escena)
                salida["objetos"] = objetos.donde_estan(libro.nucleo, escena)
        return salida

    def _con_fecha_supuesta(self, libro, escena, cuando, anterior):
        """(la teoría con la fecha que hay que suponerle a la escena, cómo se le explica al modelo)."""
        datos, teoria = libro.historia.escenas[escena], libro.proyecto.ghost
        fechada = datos.cuando or datos.sin_anio or datos.tras
        if cuando not in (None, ""):
            if fechada:
                raise ErrorGhost(f"la escena {escena} ya dice cuándo pasa; «cuando» es para una que aún no lo dice")
            cuando = " ".join(str(cuando).split())
            linea, supuesto = f"cuando {cuando}", f"Calculado como si la escena pasara el {cuando}."
        elif anterior and not fechada and libro.historia.genero.admite("tras"):
            linea = f"tras {anterior} como mucho 1d"
            supuesto = (
                f"La escena aún no dice cuándo pasa: calculado como si fuera justo después de la escena "
                f"{anterior}. Si pasa en otro momento (un salto atrás, años después), pide el estado con «cuando»."
            )
        else:
            return teoria, None
        fechado = plan.con_fecha(teoria, escena, linea)
        return (fechado, supuesto) if fechado else (teoria, None)

    # Pulir

    def revisar(self, proyecto, escena=None, ia=True, repaso=False):
        """Lo que queda por pulir: estilo, auditor (¿cuenta el texto lo anotado? ¿anotó lo que cuenta?) y crítico.
        Con «escena» e «ia», pasa el auditor y el crítico por esa escena; sin «escena», da lo abierto del libro. Con «repaso»,
        el crítico solo mira si se ha arreglado lo que ya había señalado."""
        libro, fallos = self.libro(proyecto), []
        if escena is not None:
            escena = str(escena)
            sintaxis.conocido(escena, libro.escenas, "escena")
            self._prosa(libro.prosas, escena)  # falla si no está escrita
            if ia:
                fallos = libro.cuaderno.revisar(escena, libro.nucleo, libro.origen, turno=self.turno, repaso=repaso)
        abiertos, sin_revisar = libro.hallazgos(escena)
        salida = {
            "abiertos": abiertos,
            "sin_revisar": sin_revisar,
            "como": "Cada hallazgo se cierra reescribiendo la escena (desaparece al volver a revisarla) o con "
            "«descartar» y un motivo, si es una decisión tuya.",
        }
        if fallos:
            salida["error"] = f"El {', '.join(fallos)} no dio una respuesta completa: vuelve a pedir «revisar»."
        return salida

    def descartar(self, proyecto, id, motivo):
        """Deja un hallazgo como decidido: no se arregla, y por qué. Queda escrito."""
        libro = self.libro(proyecto)
        return {"descartado": id, "quedan": libro.cuaderno.descartar(id, motivo)}

    @staticmethod
    def _prosa(prosas, escena):
        if escena not in prosas:
            raise ErrorGhost(f"la escena {escena} todavía no tiene texto")
        return prosas[escena]

    # El grafo: consultar la historia (o una saga) sin cambiar nada

    def grafo(self, proyecto, ver="historia", desde=None, hasta=None):
        """Una vista del grafo como texto; cada enlace dice entre corchetes a dónde lleva."""
        return self._vista(proyecto, ver, desde=desde, hasta=hasta)

    def impacto(self, proyecto, que):
        """Qué escenas habría que releer si cambia algo, y por qué."""
        return self._vista(proyecto, f"impacto:{que}")

    def cambios(self, proyecto, version=None):
        """Qué cambió desde la última versión guardada (o desde «version») y qué hay que releer."""
        if str(proyecto).endswith(EXTENSION):
            raise ErrorGhost("en una saga, pide «cambios» de cada libro")
        return self._vista(proyecto, "revisar", version=version)

    def buscar(self, proyecto, que):
        archivo = self._archivo(proyecto)
        return {"resultados": self.taller.grafos.buscar({"archivo": archivo, "q": str(que)})}

    def saga(self, nombre):
        """Los libros de una saga y lo que no encaja entre ellos."""
        archivo = nombre if str(nombre).endswith(EXTENSION) else f"{nombre}{EXTENSION}"
        historia = self.taller.historias.ver(self._archivo(archivo))
        return {
            "titulo": historia["titulo"],
            "libros": historia["saga"]["libros"],
            "mundos": historia["saga"]["mundos"],
            "encajan": not historia["avisos"],
            "avisos": [
                {
                    "motivo": aviso["motivo"],
                    "escena": aviso["escena"],
                    "donde": [f"{hecho['archivo']}, línea {hecho['linea']}" for hecho in aviso["hechos"]],
                }
                for aviso in historia["avisos"]
            ],
            "quiza_dos_personas": [
                f'{duda["motivo"]}. Si son dos, añade al .saga: distinto "{duda["nombre"]}" en {duda["numero"]}'
                for duda in historia["saga"]["dudas"]
            ],
        }

    def _vista(self, proyecto, ver, **filtros):
        archivo = self._archivo(proyecto)
        try:
            vista, args = para_ia.destino(ver)
            datos = self.taller.grafos.ver({"archivo": archivo, "vista": vista, "args": args, **filtros})
        except ErrorGrafo as e:
            raise ErrorGhost(str(e)) from None
        return {"ver": ver or "historia", "texto": para_ia.a_ia(datos)}

    def _archivo(self, proyecto):
        """El archivo de un proyecto (NOMBRE) o de una saga (NOMBRE.saga)."""
        if not isinstance(proyecto, str) or not proyecto.endswith(EXTENSION):
            return self.abrir(proyecto).archivo
        if not NOMBRE.fullmatch(proyecto[: -len(EXTENSION)]) or not (self.carpeta / proyecto).is_file():
            raise ErrorGhost(f"no existe la saga {proyecto}")
        return proyecto
