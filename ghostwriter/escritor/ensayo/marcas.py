"""Las citas del texto, como las ven el modelo y el autor: [1], [2]… En el manuscrito son [[cita plan-1]].

El número es el puesto de la prueba en la lista de su sección: las notas de las ideas que sostiene.
"""

from __future__ import annotations

import re

from ghostwriter.fuentes import cifras, documentos, literal
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones

MARCA = re.compile(r"\s*\[((?:\d+|propio)(?:\s*(?:,|;|y)\s*\d+)*)\]", re.IGNORECASE)
CITA = re.compile(r"\s*\[\[\s*(cita|propio)\b([^\]]*)\]\]")
FINAL = re.compile(r"[.!?…]*[»”\")]*\s*$")
# Lo que algunos modelos añaden al acabar: su propia lista de fuentes
APARATO = re.compile(
    r"(?i)^(\*\*)?(fuentes?|referencias?|bibliograf[íi]a|notas?|pruebas?)\b[^.]{0,30}:?(\*\*)?$|^\[\d+\]\s"
)


def pruebas(historia, escena, anotado=""):
    """Los nombres de las notas que se pueden citar en una sección, en orden: el puesto es su número."""
    nombres = []
    for piezas, _ in historia.escenas[escena].debe:
        if piezas[0] == "sostiene":
            nombres += historia.ideas[piezas[1]].notas
        elif piezas[0] == "cita":
            nombres += piezas[1:]
    for m in CITA.finditer(anotado):
        nombres += _nombres(m) if m[1] == "cita" else []
    return [nombre for nombre in dict.fromkeys(nombres) if nombre in historia.notas]


def para_el_autor(historia, escena, anotado, carpeta):
    """Las pruebas de una sección, con su número, de dónde salen y si el texto las cita."""
    citadas = {nombre for m in CITA.finditer(anotado) if m[1] == "cita" for nombre in _nombres(m)}
    salida = []
    for n, nombre in enumerate(pruebas(historia, escena, anotado), 1):
        nota = historia.notas[nombre]
        salida.append(
            {
                "n": n,
                "texto": nota.texto,
                "referencia": historia.fuentes[nota.fuente].como_se_cita,
                "pagina": _pagina(nota, historia.fuentes[nota.fuente], carpeta),
                "citada": nombre in citadas,
            }
        )
    return salida


def _pagina(nota, fuente, carpeta):
    try:
        return literal.pagina(nota.texto, documentos.leer(carpeta, fuente.archivo))
    except (ErrorGhost, OSError):
        return None  # ya hay un aviso de que no se puede leer


def a_marcas(historia, escena, anotado):
    """El texto anotado, para leerlo: las citas como [1] y sin las demás anotaciones."""
    lista = pruebas(historia, escena, anotado)

    def marca(m):
        if m[1] == "propio":
            return " [propio]"
        numeros = sorted({lista.index(nombre) + 1 for nombre in _nombres(m) if nombre in lista})
        return f" [{', '.join(map(str, numeros))}]" if numeros else ""

    return anotaciones.limpiar(CITA.sub(marca, anotado)).strip()


def a_citas(historia, escena, prosa, anotado="", del_autor=False):
    """El texto con marcas, listo para el manuscrito. Al autor se le dice si una marca no existe; al modelo se le quita,
    y si da un dato de una prueba sin decir de cuál, se le pone."""
    lista = pruebas(historia, escena, anotado)
    if not del_autor:
        prosa = _atribuir(historia, lista, _sin_aparato(prosa, historia.escenas[escena].titulo))

    def cita(m):
        if m[1].lower() == "propio":
            return "[[propio]]"
        numeros = list(dict.fromkeys(map(int, re.findall(r"\d+", m[1]))))
        malos = [n for n in numeros if not 1 <= n <= len(lista)]
        if malos and del_autor:
            raise ErrorGhost(f"en la escena {escena} no hay ninguna prueba [{malos[0]}]: van de la 1 a la {len(lista)}")
        buenas = [sintaxis.entrecomillar(lista[n - 1]) for n in numeros if n not in malos]
        return f"[[cita {' '.join(buenas)}]]" if buenas else ""

    return re.sub(r"\]\]\[\[cita (?=[^\]]*\]\])", " ", MARCA.sub(cita, prosa))


def en_marcas(historia, escena, motivo, anotado=""):
    """Un aviso que habla de [plan-1], dicho con el número que ve quien escribe."""
    lista = pruebas(historia, escena, anotado)

    def numero(m):
        return f"[{lista.index(m[1]) + 1}]" if m[1] in lista else m[0]

    return re.sub(r"\[([^\[\]\s]+)\]", numero, motivo).replace("sus notas", "sus pruebas")


def _nombres(m):
    return [pieza for pieza, _ in sintaxis.trocear(m[2])]


def _sin_aparato(prosa, titulo):
    """Sin el título de la sección repetido arriba ni una lista de fuentes abajo."""
    lineas = prosa.strip().split("\n")
    if sintaxis.llano(lineas[0]).strip("*# .:") == sintaxis.llano(titulo).strip("*# .:"):
        lineas.pop(0)
    while lineas and (not lineas[-1].strip() or APARATO.match(lineas[-1].strip())):
        lineas.pop()
    return "\n".join(lineas).strip()


def _atribuir(historia, lista, prosa):
    """Un dato que está en una sola de las pruebas, en un párrafo que no cita ninguna, sale de ella."""
    valores = {n: cifras.valores_de(historia.notas[nombre].texto) for n, nombre in enumerate(lista, 1)}
    parrafos = []
    for parrafo in prosa.split("\n"):
        if not MARCA.search(parrafo):
            frases = re.split(r"(?<=[.!?…])(?=\s)", parrafo)
            parrafo = "".join(_con_su_prueba(frase, valores) for frase in frases)
        parrafos.append(parrafo)
    return "\n".join(parrafos)


def _con_su_prueba(frase, valores):
    datos = [cifra for cifra in cifras.en(frase) if cifra.es_dato]
    de_quien = {n for cifra in datos for n, suyos in valores.items() if cifra.valores & suyos}
    if not datos or len(de_quien) != 1:
        return frase
    final = FINAL.search(frase)
    return f"{frase[: final.start()]} [{de_quien.pop()}]{final[0]}"
