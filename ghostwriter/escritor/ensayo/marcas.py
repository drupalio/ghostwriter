"""Las citas del texto, como las ven el modelo y el autor: [1], [2]… En el manuscrito son [[cita plan-1]].

El número es el puesto de la prueba en la lista de su sección: las notas de las ideas que sostiene.
"""

from __future__ import annotations

import re

from ghostwriter.escritor.ensayo import comillas
from ghostwriter.fuentes import cifras, documentos, literal, notas
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones

MARCA = re.compile(r"\s*\[((?:\d+|propio)(?:\s*(?:,|;|y)\s*\d+)*)\]", re.IGNORECASE)
FUERA_DE_SU_FRASE = re.compile(r"([.!?…])((?:\s*\[\d[\d\s,;y]*\])+)(?=\s|$)")  # «…las pérdidas. [2]»
FRASES = re.compile(r"(?<=[.!?…])(?=\s)")
CITA = re.compile(r"\s*\[\[\s*(cita|propio)\b([^\]]*)\]\]")
DE_ESAS_COMILLAS = re.compile(rf"«(?P<dicho>[^»]+)»(?P<punto>[.,;]?)(?P<marca>{MARCA.pattern})", re.IGNORECASE)
UNA_CIFRA = re.compile(r"[\d.,]*\d (?:%|\w+)")  # con lo que cuenta: «6 kilómetros»
FINAL = re.compile(r"[.!?…]*[»”\")]*\s*$")
# Lo que algunos modelos añaden al acabar: su propia lista de fuentes
APARATO = re.compile(
    r"(?i)^(\*\*)?(fuentes?|referencias?|bibliograf[íi]a|notas?|pruebas?)\b[^.]{0,30}:?(\*\*)?$|^\[\d+\]\s"
)


def pruebas(historia, escena, anotado=""):
    """Los nombres de las notas que se pueden citar en una sección, en orden: el puesto es su número. También las que le dan
    la razón a quien le lleva la contraria: hay que contestarle con ellas delante."""
    nombres = []
    for piezas, _ in historia.escenas[escena].debe:
        if piezas[0] == "sostiene":
            nombres += historia.ideas[piezas[1]].notas
        elif piezas[0] == "contesta":
            nombres += historia.objeciones[piezas[1]].notas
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
    y se le pone lo que se deja: de qué prueba sale un dato, y quién dice lo que solo dice alguien."""
    lista = pruebas(historia, escena, anotado)
    if not del_autor:
        prosa = FUERA_DE_SU_FRASE.sub(r"\2\1", _sin_aparato(prosa, historia.escenas[escena].titulo))
        prosa = _la_de_sus_comillas(historia, lista, comillas.encajar(prosa))
        prosa = _con_la_de_su_cifra(historia, lista, _atribuir(historia, lista, prosa))
        prosa = _decir_quien(historia, lista, prosa)

    def cita(m):
        if m[1].lower() == "propio":
            return "[[propio]]"
        numeros = _numeros(m)
        malos = [n for n in numeros if not 1 <= n <= len(lista)]
        if malos and del_autor:
            raise ErrorGhost(f"en la escena {escena} no hay ninguna prueba [{malos[0]}]: van de la 1 a la {len(lista)}")
        buenas = [sintaxis.entrecomillar(lista[n - 1]) for n in numeros if n not in malos]
        return f"[[cita {' '.join(buenas)}]]" if buenas else ""

    return re.sub(r"\]\]\[\[cita (?=[^\]]*\]\])", " ", MARCA.sub(cita, prosa))


def con_otras_pruebas(historia, escena, prosa, detras_de, nombres, anotado=""):
    """La cita que va detrás de un trozo, cambiada por la de esas notas; si no son ninguna, se quita, y si no había, se pone."""
    lista = pruebas(historia, escena, anotado)
    nueva = "".join(
        f" [{lista.index(nombre) + 1}]" if nombre in lista else f"[[cita {sintaxis.entrecomillar(nombre)}]]"
        for nombre in nombres
    )
    for m in sorted([*MARCA.finditer(prosa), *CITA.finditer(prosa)], key=lambda m: m.start()):
        if _seguido(prosa[: m.start()]).endswith(_seguido(detras_de)):
            return f"{prosa[: m.start()]}{nueva}{prosa[m.end() :]}"
    sin_punto = detras_de.rstrip(" .…")
    return prosa.replace(sin_punto, sin_punto + nueva, 1)


def _seguido(trozo):
    return " ".join(MARCA.sub("", CITA.sub("", trozo)).split())


def en_marcas(historia, escena, motivo, anotado=""):
    """Un aviso que habla de [plan-1], dicho con el número que ve quien escribe."""
    lista = pruebas(historia, escena, anotado)

    def numero(m):
        return f"[{lista.index(m[1]) + 1}]" if m[1] in lista else m[0]

    return re.sub(r"\[([^\[\]\s]+)\]", numero, motivo).replace("sus notas", "sus pruebas")


def _numeros(m):
    return list(dict.fromkeys(map(int, re.findall(r"\d+", m[1]))))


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
    """Un dato que está en una sola de las pruebas, en un párrafo que no cita ninguna, sale de ella. Si no está en las de
    su sección, puede venir de otra: el modelo ve cómo acaba la anterior."""
    de_todas = {nota: cifras.valores_de(historia.notas[nota].texto) for nota in historia.notas}
    valores = {f" [{n}]": de_todas[nombre] for n, nombre in enumerate(lista, 1)}
    de_otras = {
        f"[[cita {sintaxis.entrecomillar(nota)}]]": suyos for nota, suyos in de_todas.items() if nota not in lista
    }
    parrafos = []
    for parrafo in prosa.split("\n"):
        if not MARCA.search(parrafo):
            frases = [_con_su_prueba(_con_su_prueba(frase, valores), de_otras) for frase in FRASES.split(parrafo)]
            parrafo = "".join(frases)
        parrafos.append(parrafo)
    return "\n".join(parrafos)


def _con_la_de_su_cifra(historia, lista, prosa):
    """«Los 6 kilómetros de hoy no llegan a los 25 que recomienda el servicio [1]»: los seis los dice otra nota, y se cita detrás de ellos."""
    dicen = {nombre: sintaxis.llano(nota.texto) for nombre, nota in historia.notas.items()}

    def la_que_dice(cantidad):
        entera = re.compile(rf"(?<!\w){re.escape(sintaxis.llano(cantidad))}(?!\w)")
        suyas = [nombre for nombre, dice in dicen.items() if entera.search(dice)]
        return f"[[cita {sintaxis.entrecomillar(suyas[0])}]]" if len(suyas) == 1 else ""

    def con_ella(frase):
        citadas = [lista[n - 1] for m in MARCA.finditer(frase) for n in _numeros(m) if 1 <= n <= len(lista)]
        citadas += [nombre for m in CITA.finditer(frase) if m[1] == "cita" for nombre in _nombres(m) if nombre in dicen]
        dichas = cifras.valores_de("\n".join(historia.notas[nombre].texto for nombre in citadas))
        for cifra in reversed(cifras.en(frase)) if citadas else []:
            cantidad = UNA_CIFRA.match(frase, cifra.desde)
            if cantidad and cifra.es_dato and not cifra.valores & dichas:
                frase = f"{frase[: cantidad.end()]}{la_que_dice(cantidad[0])}{frase[cantidad.end() :]}"
        return frase

    return "\n".join("".join(map(con_ella, FRASES.split(parrafo))) for parrafo in prosa.split("\n"))


def _la_de_sus_comillas(historia, lista, prosa):
    """La cita de unas palabras entre comillas es la de la nota que las dice: el modelo copiaba bien y ponía otro número."""
    dicen = {nombre: sintaxis.llano(nota.texto) for nombre, nota in historia.notas.items()}

    def cambia(m):
        palabras = sintaxis.llano(m["dicho"]).strip(" .,;:")
        citadas = [lista[int(n) - 1] for n in re.findall(r"\d+", m["marca"]) if 1 <= int(n) <= len(lista)]
        suyas = [nombre for nombre, dice in dicen.items() if palabras in dice]
        if len(palabras.split()) < comillas.DE_UNA_CITA or len(suyas) != 1 or suyas[0] in citadas:
            return m[0]
        return f"«{m['dicho']}»{m['punto']}[[cita {sintaxis.entrecomillar(suyas[0])}]]"

    return DE_ESAS_COMILLAS.sub(cambia, prosa)


def _decir_quien(historia, lista, prosa):
    """«Explica que no arregla nada» lo cuenta un documento, pero no lo prueba: la frase que lo cita dice de quién es. Si en
    ella hay además otras pruebas, se dice solo delante de la suya. En la duda no se pone: decir que alguien ha dicho lo que no
    ha dicho es peor que no decir quién lo dice, y de eso ya se avisa."""

    def quienes(m):
        """Los que dicen lo que respalda una cita, si solo lo dice alguien."""
        nombres = _nombres(m) if m.re is CITA else [lista[n - 1] for n in _numeros(m) if 1 <= n <= len(lista)]
        suyas = [historia.notas[nombre] for nombre in nombres if nombre in historia.notas]
        de_oidas = all(notas.solo_lo_dice_alguien(nota.texto) for nota in suyas)
        return [notas.de_quien(nota, historia.fuentes) for nota in suyas] if de_oidas else []

    def dicha(frase):
        citas = sorted([*MARCA.finditer(frase), *CITA.finditer(frase)], key=lambda m: m.start())
        dichas = [(m, quienes(m)) for m in citas if m[1].lower() != "propio"]
        if not any(quien for _, quien in dichas) or notas.LO_ATRIBUYE.search(frase):
            return frase
        if notas.LO_PIENSA_QUIEN_ESCRIBE.search(frase):  # lo que piensa es suyo; la razón que da, de quien la dijo
            dichas = [
                (m, quien)
                for m, quien in dichas
                if notas.LA_RAZON.search(MARCA.sub("", CITA.sub("", frase[: m.start()])))
            ]
        elif all(quien for _, quien in dichas) and _cierra_la_frase(frase, dichas[-1][0]):
            return notas.con_quien_lo_dice(frase, [uno for _, quien in dichas for uno in quien])
        donde = {
            tuple(quien): m for m, quien in reversed(dichas)
        }  # si cita dos veces a la misma persona, basta con decirlo una
        for m, quien in reversed(dichas):
            juntas = [de_otra for otra, de_otra in dichas if otra is not m and _pegadas(frase, m, otra)]
            if (
                quien and donde[tuple(quien)] is m and all(juntas)
            ):  # si con la suya va otra, no se sabe qué parte es suya
                frase = f"{frase[: m.start()]}, según {sintaxis.con_y(dict.fromkeys(quien))}{frase[m.start() :]}"
        return frase

    return "\n".join("".join(map(dicha, FRASES.split(parrafo))) for parrafo in prosa.split("\n"))


def _cierra_la_frase(frase, cita):
    """Si detrás de la cita ya no se dice nada. Si se dice, es del autor: «aunque no haya dinero para las dos [1], la rapidez sería…»."""
    return not re.search(r"\w", frase[cita.end() :])


def _pegadas(frase, una, otra):
    """Si entre las dos citas no se dice nada."""
    primera, segunda = sorted((una, otra), key=lambda m: m.start())
    return not re.search(r"\w", MARCA.sub("", CITA.sub("", frase[primera.end() : segunda.start()])))


def _con_su_prueba(frase, valores):
    """`valores`: {la cita, tal como se escribe: los datos que da}"""
    if CITA.search(frase) or MARCA.search(frase):
        return frase
    datos = [cifra for cifra in cifras.en(frase) if cifra.es_dato]
    de_quien = {n for cifra in datos for n, suyos in valores.items() if cifra.valores & suyos}
    if not datos or len(de_quien) != 1:
        return frase
    final = FINAL.search(frase)
    return f"{frase[: final.start()]}{de_quien.pop()}{final[0]}"
