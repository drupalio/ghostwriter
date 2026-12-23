"""Los cambios de la pantalla de la saga, hechos sobre el texto del .saga.

Cada acción toca solo sus líneas: los comentarios, los espacios y lo escrito a mano se quedan como estaban.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.saga import formato
from ghostwriter.saga.formato import PRINCIPAL, TOKEN


def cambiar(texto, accion, **datos):
    """El texto de la saga después de una de las ACCIONES."""
    if accion not in ACCIONES:
        raise ErrorGhost(f"no sé hacer «{accion}» en una saga")
    archivo = _Archivo(texto)
    ACCIONES[accion](archivo, datos)
    nuevo = archivo.texto()
    formato.leer(nuevo)  # si no se puede leer, no se guarda
    return nuevo


@dataclass
class _Fila:
    texto: str | None  # None: la línea se quita
    verbo: str | None = None
    args: list = field(default_factory=list)

    def reescribir(self, texto):
        """Cambia la línea y conserva su comentario."""
        nota = next((token for token in TOKEN.findall(self.texto) if token.startswith("#")), "")
        self.texto = texto + (f"  {nota}" if nota else "")


class _Archivo:
    def __init__(self, texto):
        self.saga = formato.leer(texto)
        self.filas = []
        for linea in texto.splitlines():
            piezas = [pieza for pieza, _ in sintaxis.trocear(linea)]
            self.filas.append(_Fila(linea, piezas[0], piezas[1:]) if piezas else _Fila(linea))

    def texto(self):
        return "\n".join(f.texto for f in self.filas if f.texto is not None).rstrip("\n") + "\n"

    def de(self, verbo, cuantos=None):
        """Las filas de un verbo (con ese número de argumentos, si se dice)."""
        return [f for f in self.filas if f.verbo == verbo and cuantos in (None, len(f.args))]

    def numero(self, datos):
        """El número de libro que dice la petición, si existe."""
        numero, cuantos = datos.get("numero"), len(self.de("libro"))
        sintaxis.exigir(
            isinstance(numero, int) and 1 <= numero <= cuantos, f"un libro de la saga: no hay libro {numero}"
        )
        return numero

    def renumerar(self, nuevos):
        """Lleva lo dicho de cada libro a su número nuevo. `nuevos`: {el de antes: el de ahora, o None si se va}."""
        for fila in self.de("distinto", 3) + self.de("mismo", 3):
            numero = nuevos[int(fila.args[2])]
            if numero is None:
                fila.texto = None
            else:
                fila.reescribir(f"{fila.verbo} {formato.entre_comillas(fila.args[0])} en {numero}")


def _limpio(texto, que):
    texto = " ".join(str(texto or "").split()).replace('"', "'")
    sintaxis.exigir(texto, que)
    return texto


def _linea_libro(ruta, mundo):
    return f'libro "{ruta}"' + ("" if mundo == PRINCIPAL else f" mundo {formato.entre_comillas(mundo)}")


# La saga y sus libros


def _titulo(archivo, datos):
    archivo.de("saga")[0].reescribir(f'saga "{_limpio(datos.get("titulo"), "un título para la saga")}"')


def _orden(archivo, datos):
    libros, orden = archivo.de("libro"), list(datos.get("orden") or [])
    sintaxis.exigir(
        sorted(orden) == list(range(1, len(libros) + 1)), "cada libro de la saga una vez, en su orden nuevo"
    )
    textos = [fila.texto for fila in libros]
    for fila, viejo in zip(libros, orden):
        fila.texto = textos[viejo - 1]
    archivo.renumerar({viejo: nuevo for nuevo, viejo in enumerate(orden, 1)})


def _anadir(archivo, datos):
    ruta, libros = _limpio(datos.get("ruta"), "un libro que añadir"), archivo.saga.libros
    if ruta in [libro.ruta for libro in libros]:
        raise ErrorGhost(f"«{ruta}» ya es un libro de la saga")
    ultimo = archivo.filas.index(archivo.de("libro")[-1])
    archivo.filas.insert(ultimo + 1, _Fila(_linea_libro(ruta, libros[-1].mundo)))


def _quitar(archivo, datos):
    quitado, libros = archivo.numero(datos), archivo.de("libro")
    if len(libros) == 1:
        raise ErrorGhost("es el único libro de la saga: añade otro antes de quitarlo")
    libros[quitado - 1].texto = None
    archivo.renumerar(
        {numero: None if numero == quitado else numero - (numero > quitado) for numero in range(1, len(libros) + 1)}
    )


def _mundo(archivo, datos):
    puesto = archivo.numero(datos) - 1
    mundo = _limpio(datos.get("mundo") or PRINCIPAL, "")
    archivo.de("libro")[puesto].reescribir(_linea_libro(archivo.saga.libros[puesto].ruta, mundo))


# Quién es quién


def _mismo(archivo, datos):
    """Dos nombres son la misma persona o cosa."""
    a = archivo.saga.nombre(_limpio(datos.get("nombre"), "un nombre"))
    b = archivo.saga.nombre(_limpio(datos.get("otro"), "otro nombre"))
    if a == b:
        raise ErrorGhost(f"{datos['nombre']} y {datos['otro']} ya cuentan como el mismo")
    archivo.filas.append(_Fila(f"mismo {formato.entre_comillas(a)} {formato.entre_comillas(b)}"))


def _separar(archivo, datos):
    """Deshace «mismo»."""
    nombre = datos.get("nombre")
    filas = [fila for fila in archivo.de("mismo", 2) if fila.args[1] == nombre]
    sintaxis.exigir(filas, f"un nombre unido a otro: {nombre} no lo está")
    for fila in filas:
        fila.texto = None


def _distinto(archivo, datos):
    """En ese libro, quien se llama así es otra persona."""
    numero, nombre = archivo.numero(datos), _limpio(datos.get("nombre"), "un nombre")
    if nombre in archivo.saga.distintos.get(numero, ()):
        raise ErrorGhost(f"{nombre} ya es otro en el libro {numero}")
    for fila in archivo.de("mismo"):
        if fila.args == [nombre, "en", str(numero)]:  # lo contrario de lo que dijo antes
            fila.texto = None
    archivo.filas.append(_Fila(f"distinto {formato.entre_comillas(nombre)} en {numero}"))


def _igual(archivo, datos):
    """Deshace «distinto»."""
    numero, nombre = archivo.numero(datos), datos.get("nombre")
    filas = [fila for fila in archivo.de("distinto") if (fila.args[0], int(fila.args[2])) == (nombre, numero)]
    sintaxis.exigir(filas, f"un nombre separado: {nombre} no lo está en el libro {numero}")
    for fila in filas:
        fila.texto = None


def _seguro(archivo, datos):
    """En ese libro es quien parece: que la app no vuelva a preguntarlo."""
    numero, nombre = archivo.numero(datos), _limpio(datos.get("nombre"), "un nombre")
    sintaxis.exigir(
        nombre not in archivo.saga.distintos.get(numero, ()),
        f"un nombre sin separar: {nombre} es otro en el libro {numero}",
    )
    if nombre not in archivo.saga.seguros.get(numero, ()):
        archivo.filas.append(_Fila(f"mismo {formato.entre_comillas(nombre)} en {numero}"))


ACCIONES = {
    "titulo": _titulo,
    "orden": _orden,
    "anadir": _anadir,
    "quitar": _quitar,
    "mundo": _mundo,
    "mismo": _mismo,
    "separar": _separar,
    "distinto": _distinto,
    "igual": _igual,
    "seguro": _seguro,
}
