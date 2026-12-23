"""Lo que pasa en una escena, propuesto en líneas .ghost."""

from __future__ import annotations

import re

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje import fechas, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.sintaxis import entrecomillar

ESCENA = """Lees UNA escena de una novela y anotas los hechos que el texto afirma.
Anota todos los que estén; si algo no está, null o lista vacía. No inventes.
Cada «cita» es un trozo corto copiado LETRA POR LETRA del texto de la escena, no de estas listas.

- lugar: sitio de la lista donde ocurre la acción. El texto puede nombrarlo de otra forma o en
  minúscula («llegó al café» es Café). Primero copia en «cita» las palabras que lo indican. Si se
  menciona más de un sitio, el lugar es donde están los personajes, no el que recuerdan o sueñan.
- presentes: todos los personajes que están físicamente en la escena, actúen o no. No cuentes a
  quien solo se nombra, se recuerda o se sueña.
- fecha: solo si el texto da un año o una fecha. «valor» es AAAA, AAAA-MM o AAAA-MM-DD.
  «hora» es HH:MM de 24 horas («las diez de la noche» es 22:00), o null.
- edades: cada edad que el texto da a un personaje en ese momento, en cifras. «Sopló treinta velas»
  es 30. Si «mañana cumple 30», hoy tiene 29.
- saberes: cada vez que un personaje se entera de un secreto de la lista o habla de él.
    revela   = «personaje» se lo cuenta a «oyentes». Si alguien lo cuenta, la acción es revela.
    descubre = «personaje» se entera por primera vez.
    menciona = «personaje» habla o piensa en ello y ya lo sabía. No cuenta como revelar.
- titulo: de dos a cuatro palabras."""


HORA = re.compile(r"([01]?\d|2[0-3]):[0-5]\d")
UNIDADES = (
    "cero un dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete "
    "dieciocho diecinueve veinte veintiun veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete "
    "veintiocho veintinueve".split()
)
DECENAS = {30: "treinta", 40: "cuarenta", 50: "cincuenta", 60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa"}


def leer_escena(ident, texto, historia, modelo, pensar):
    """(título, líneas .ghost, lo descartado)."""
    fichas = (
        f"Personajes: {', '.join(historia.personajes)}\nLugares: "
        + ", ".join(f"{lugar} (en {padre})" if padre else lugar for lugar, padre in historia.lugares.items())
        + "\nSecretos:\n"
        + "\n".join(f"- {secreto}: {que}" for secreto, que in historia.secretos.items())
    )
    instrucciones = f"{ESCENA}\n\n{fichas}"
    return a_lineas(
        ollama.pedir(instrucciones, f"ESCENA {ident}\n\n{texto}", _esquema(historia), modelo, pensar), texto
    )


def _esquema(historia):
    """La forma de la respuesta: solo caben los personajes, lugares y secretos que hay."""
    quien = esquemas.uno_de(historia.personajes)
    lugar, saberes = {"type": "null"}, {"type": "array", "maxItems": 0}
    if historia.lugares:
        lugar = esquemas.o_nada(esquemas.obj(cita=TXT, nombre=esquemas.uno_de(historia.lugares)))
    if historia.secretos:
        saber = esquemas.obj(
            cita=TXT,
            personaje=quien,
            secreto=esquemas.uno_de(historia.secretos),
            accion=esquemas.uno_de(["revela", "descubre", "menciona"]),
            oyentes=esquemas.lista(quien, 6),
        )
        saberes = esquemas.lista(saber, 6)
    return esquemas.obj(
        lugar=lugar,
        presentes=esquemas.lista(quien, len(historia.personajes)),
        fecha=esquemas.o_nada(esquemas.obj(cita=TXT, valor=TXT, hora=esquemas.o_nada(TXT))),
        edades=esquemas.lista(esquemas.obj(cita=TXT, personaje=quien, anios={"type": "integer"}), 6),
        saberes=saberes,
        titulo=TXT,
    )


def a_lineas(respuesta, texto):
    """Convierte la respuesta en líneas .ghost. Lo que no se puede respaldar se aparta."""
    plano = " ".join(texto.split())
    lineas, descartes = [], []

    def anadir(linea, cita):
        hallada = citas.hallada(cita, plano)
        if hallada:
            lineas.append(f'{linea} | "{hallada}"')
        else:
            descartes.append(f"{linea} (cita que no está en el texto: {sintaxis.limpio(cita)})")

    fecha, lugar = respuesta["fecha"], respuesta["lugar"]
    if fecha and fecha["valor"][:1].isdigit():
        try:
            anadir(_cuando(fecha), fecha["cita"])
        except ErrorGhost as e:
            descartes.append(str(e))
    if lugar:
        anadir(f"en {entrecomillar(lugar['nombre'])}", lugar["cita"])
    if respuesta["presentes"]:
        lineas.append("presentes " + ", ".join(map(entrecomillar, dict.fromkeys(respuesta["presentes"]))))
    for edad in respuesta["edades"]:
        linea = f"edad {entrecomillar(edad['personaje'])} {edad['anios']}"
        if dice_numero(edad["cita"], edad["anios"]):
            anadir(linea, edad["cita"])
        else:
            descartes.append(f"{linea} (la cita no dice ese número)")
    for saber in respuesta["saberes"]:
        anadir(_saber(saber), saber["cita"])
    return sintaxis.limpio(respuesta["titulo"]), list(dict.fromkeys(lineas)), descartes


def _cuando(fecha):
    dia = re.sub(r"(-00)+$", "", fecha["valor"])
    primero, ultimo = fechas.leer_fecha(dia)
    con_hora = primero == ultimo and fecha["hora"] and HORA.fullmatch(fecha["hora"])
    return f"cuando {dia}" + (f" {fecha['hora']}" if con_hora else "")


def _saber(saber):
    accion = saber["accion"]
    quien_y_que = f"{entrecomillar(saber['personaje'])} {entrecomillar(saber['secreto'])}"
    if accion != "revela":
        return f"{accion} {quien_y_que}"
    oyentes = [oyente for oyente in dict.fromkeys(saber["oyentes"]) if oyente != saber["personaje"]]
    if not oyentes:  # contarlo sin que nadie lo oiga es hablar de ello
        return f"menciona {quien_y_que}"
    return f"revela {quien_y_que} a {', '.join(map(entrecomillar, oyentes))}"


def dice_numero(cita, numero):
    """¿La cita dice esa edad, en cifras o en letras? «Nací en el año de 18**» no es tener 18 años."""
    cita = cita.lower()
    if re.search(rf"(?<!año de )(?<!año )\b{numero}\b(?![*\d])", cita):
        return True
    en_letras = _en_letras(numero)
    return bool(en_letras) and re.search(rf"\b{en_letras}", cita) is not None


def _en_letras(numero):
    if not 0 < numero <= 100:
        return ""
    if numero < 30:
        return UNIDADES[numero]
    if numero == 100:
        return "cien"
    decena = DECENAS[numero // 10 * 10]
    return f"{decena} y {UNIDADES[numero % 10]}" if numero % 10 else decena
