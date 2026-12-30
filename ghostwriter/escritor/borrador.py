"""El borrador de una historia: lo que escribe la IA se queda aquí hasta que el autor lo aprueba."""

from __future__ import annotations

from ghostwriter import disco
from ghostwriter.arnes import plan, texto
from ghostwriter.arnes.arnes import Arnes
from ghostwriter.arnes.libro import Libro
from ghostwriter.arnes.proyecto import Proyecto
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones
from ghostwriter.revision.cuaderno import Cuaderno

NOMBRE = "borrador"


class Original:
    """La historia del autor. Solo se cambia al aprobar, y siempre se puede deshacer."""

    def __init__(self, taller, archivo):
        self.taller, self.archivo = taller, archivo
        self.ruta = taller.carpeta.ruta(archivo)

    def abrir(self):
        ghost = self.ruta.read_text(encoding="utf-8")
        manuscrito = lectura.leer(ghost).manuscrito
        md = self.ruta.parent / (manuscrito[0] if manuscrito else f"{self.ruta.stem}.md")
        if not md.resolve().is_relative_to(self.ruta.parent):
            raise ErrorGhost("el manuscrito está en otra carpeta: ponlo junto a la historia para que la IA lo siga")
        prosa = md.read_text(encoding="utf-8") if md.is_file() else ""
        return Proyecto(self.ruta.stem, self.ruta, md, ghost, prosa, self.archivo)

    def aprobar_plan(self, ghost):
        actual = self.abrir()
        exigir_en_blanco(actual)
        self._guardar(actual, ghost, actual.md)

    def aprobar_escenas(self, textos, borrador):
        """Pone cada escena en su sitio del manuscrito. `borrador`: de dónde salen, con lo que se dijo de ellas."""
        actual = self.abrir()
        historia, md = lectura.leer(actual.ghost), actual.md
        for escena, prosa in textos.items():
            md = texto.poner(md, historia, escena, prosa)
        self._guardar(actual, actual.ghost, md)
        mio, suyo = Cuaderno(self.ruta.parent, self.ruta.stem, historia, texto.partir(md)), borrador.libro().cuaderno
        for escena in textos:
            mio.traer(suyo, escena)

    def declarar(self, ghost):
        """Otras fichas para la misma historia. El texto no se toca."""
        actual = self.abrir()
        self._guardar(actual, ghost, actual.md)

    def _guardar(self, actual, ghost, md):
        """Si junto no se puede leer, no se guarda nada."""
        ghost = plan.con_cabecera(ghost, actual.ghost, _nombre_del_texto(actual))
        lectura.leer(anotaciones.combinar(ghost, md)[0])
        cambios = [(actual.ruta_ghost, actual.ghost, ghost), (actual.ruta_md, actual.md, md)]
        self.taller.historial.guardar(self.archivo, cambios)


class Borrador(Arnes):
    """El arnés, trabajando en una copia de la historia. Lo que guarda no toca el original."""

    def __init__(self, taller, original, carpeta):
        super().__init__(carpeta, taller)
        self.original = original

    def abrir(self, _proyecto=NOMBRE):
        actual = self._sitio()
        leer = lambda ruta: ruta.read_text(encoding="utf-8") if ruta.is_file() else ""
        return actual._replace(ghost=leer(actual.ruta_ghost), md=leer(actual.ruta_md))

    def existe(self, _proyecto=NOMBRE):
        return True

    def libro(self, proyecto=NOMBRE):
        with self.turno:
            return _LibroAparte(self.taller, proyecto if isinstance(proyecto, Proyecto) else self.abrir())

    def supuesto(self, _proyecto, ghost, md):
        return self._sitio()._replace(ghost=ghost, md=md)

    def _sitio(self):
        original = self.original.abrir()
        ruta_md = self.carpeta / _nombre_del_texto(original)
        return Proyecto(NOMBRE, self.carpeta / f"{NOMBRE}.ghost", ruta_md, "", "", original.archivo)

    def _guardar(self, _antes, ahora):
        ahora.ruta_md.parent.mkdir(parents=True, exist_ok=True)
        disco.escribir(ahora.ruta_ghost, ahora.ghost)
        disco.escribir(ahora.ruta_md, ahora.md)

    def poner_al_dia(self, por_aprobar):
        """La copia, con lo último del original y las escenas que aún no se han aprobado ({escena: texto})."""
        original, sitio = self.original.abrir(), self._sitio()
        ghost = plan.con_cabecera(original.ghost, original.ghost, _nombre_del_texto(original))
        historia, prosas = lectura.leer(ghost), texto.partir(original.md)
        texto.exigir_en_el_plan(prosas, historia)
        self._guardar(None, sitio._replace(ghost=ghost, md=texto.montar(historia, {**prosas, **por_aprobar})))


class _LibroAparte(Libro):
    def otros_libros(self):
        """Un borrador no cambia nada en los demás libros de la saga."""
        return {}


# Lo que puede haber antes del plan: el encargo, y en un ensayo los documentos y lo que el autor ya sabe que quiere decir
DEL_ENCARGO = ("#", "genero", "historia", "manuscrito", "pide", "fuente", "nota", "tesis", "idea", "objecion")
DE_UN_POEMA = ("escena", "forma")  # y en uno recién creado, su título y su forma
SUS_DATOS = (
    "dato",
    "vida",
    "firmante",
)  # en una carta, una biografía o un contrato. En una novela, un dato es ya parte de las fichas


def exigir_en_blanco(proyecto):
    """El plan pone las fichas y las escenas: no puede pisar las del autor."""
    lineas = (linea.strip() for linea in proyecto.ghost.splitlines())
    genero = lectura.genero_de(proyecto.ghost)
    puede_haber = DEL_ENCARGO + (DE_UN_POEMA if genero.versifica else SUS_DATOS if genero.informa else ())
    if texto.partir(proyecto.md) or any(linea and not linea.startswith(puede_haber) for linea in lineas):
        raise ErrorGhost(
            "esta historia ya tiene fichas o texto, y el plan de la IA las pisaría: empieza una historia nueva, o "
            "añade tú las escenas que faltan y la IA las escribe"
        )


def _nombre_del_texto(proyecto):
    return proyecto.ruta_md.relative_to(proyecto.ruta_ghost.parent).as_posix()
