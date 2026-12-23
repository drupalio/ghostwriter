"""Objetos que importan y por qué manos pasan."""

from __future__ import annotations

import re

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje.sintaxis import entrecomillar

# Las palabras con las que un texto cuenta cada acción.
ACCION = {
    "coge": r"\b(cog|arrebat|recog|encontr|sac[óoa]|tom[óoa]|guard|agarr|rob[óoa]|quit[óoa]|se llev|recib)",
    "da": r"\b(entreg|dio|dieron|da\b|regal|pas[óo]|prest|dev[ou]lv|devuelv|tendi|ofrec|puso en)",
    "deja": r"\b(dej|tir|solt|abandon|perdi|lanz|arroj|enterr|vend)",
    "destruye": r"\b(romp|rot[ao]|quem|destru|destroz|hizo añicos|rasg)",
}
SE_LO_QUITA = r"\b(quit[óoa]|rob[óoa]|arrebat)"
CON_ARTICULO = re.compile(
    r"\b(?:el|la|los|las|un|una|unos|unas|su|sus|mi|mis|tu|tus|del|al|aquel|aquella|es[ea]|est[ea]) "
    r"([a-záéíóúñü]{3,})",
    re.IGNORECASE,
)
OBJETOS = """Clasificas palabras sacadas de una novela, según cómo se usan en ella. Para cada palabra, «clase»:
- objeto: una cosa que una persona puede coger y llevar en la mano (un arma, una llave, un libro, un instrumento).
- mueble: cosa grande o fija: puerta, mesa, coche, escalera, ventana.
- lugar: sitio, edificio, habitación o paisaje.
- persona: persona, familiar, oficio o animal.
- cuerpo: parte del cuerpo.
- otro: tiempo, sentimiento, sonido, idea, acción, comida, material.
Clasifica todas, en el mismo orden."""
CLASES = ["objeto", "mueble", "lugar", "persona", "cuerpo", "otro"]
EN_CADA_TANDA = 25  # palabras que clasificar de una vez
MANOS = """Lees UNA escena de una novela y dices qué hace cada personaje con estos objetos: {}.
«accion»: coge = lo toma, lo encuentra, lo saca o se lo guarda; usa = lo utiliza para algo; da = se lo entrega
a otro («receptor» es quien lo recibe); deja = lo suelta, lo tira o lo pierde; destruye = se rompe o se quema;
nada = solo se ve, se menciona o lo lleva encima.
«personaje»: quien hace la acción, aunque la frase diga solo «él» o «ella».
«cita»: la frase completa donde ocurre, copiada LETRA POR LETRA.

Personajes: """


def buscar_objetos(escenas, personajes, lugares, modelo, tope=20):
    """{objeto: escenas donde sale}, de los que salen en dos o más: con una sola no hay nada que seguir.
    El código reúne los nombres repetidos y la IA solo dice cuáles son objetos."""
    vetados = {parte for nombre in [*personajes, *lugares] for parte in citas.sin_articulos(nombre)}
    donde = {
        nombre: [escena for escena, prosa in escenas if citas.nombra(nombre, prosa)]
        for nombre in _nombres_de_cosas(escenas, vetados)
    }
    dudosos = sorted((nombre for nombre in donde if len(donde[nombre]) > 1), key=lambda nombre: -len(donde[nombre]))
    objetos = []
    for k in range(0, len(dudosos), EN_CADA_TANDA):
        objetos += _los_que_son_objetos(dudosos[k : k + EN_CADA_TANDA], escenas, modelo)
    return {objeto: donde[objeto] for objeto in objetos[:tope]}


def _nombres_de_cosas(escenas, vetados):
    """Las palabras que llevan artículo, cada una una vez y como sale la primera («llaves» y «llave» son la misma)."""
    formas = {}
    for _, prosa in escenas:
        for m in CON_ARTICULO.finditer(prosa):
            palabra, nombre = m[1], citas.sin_articulos(m[1])
            if nombre and nombre[0] not in vetados and palabra.islower() and citas.nombra(palabra, prosa):
                formas.setdefault(nombre, palabra)
    return formas.values()


def _los_que_son_objetos(nombres, escenas, modelo):
    muestra = []
    for nombre in nombres:
        frase = next(frase for _, prosa in escenas if (frase := citas.nombra(nombre, prosa)))
        muestra.append(f"{nombre}: {frase}")
    clase = esquemas.uno_de(CLASES)
    esquema = esquemas.obj(**{nombre: clase for nombre in nombres})
    clases = ollama.pedir_o({}, OBJETOS, "\n".join(muestra), esquema, modelo)
    return [nombre for nombre in nombres if clases.get(nombre) == "objeto"]


def buscar_manos(texto, objetos, personajes, modelo):
    """Qué pasa con esos objetos en una escena. Si la frase no lo dice claro, solo «se ve»."""
    quien = esquemas.uno_de(personajes)
    accion = esquemas.obj(
        cita=TXT,
        objeto=esquemas.uno_de(objetos),
        accion=esquemas.uno_de([*ACCION, "usa", "nada"]),
        personaje=quien,
        receptor=esquemas.o_nada(quien),
    )
    respuesta = ollama.pedir_o(
        {"acciones": []},
        MANOS.format(", ".join(objetos)) + ", ".join(personajes),
        texto,
        esquemas.obj(acciones=esquemas.lista(accion, 2 * len(objetos) + 2)),
        modelo,
    )
    plano, hechos = " ".join(texto.split()), {}
    for propuesta in respuesta["acciones"]:
        cita = _respaldo(propuesta, plano)
        hecho = _hecho(propuesta, cita) if cita else None
        if hecho:
            hechos.setdefault(hecho, cita)
    dichos = " ".join(hechos)
    lineas = [f'{hecho} | "{cita}"' for hecho, cita in hechos.items()]
    return lineas + [
        f'muestra {entrecomillar(objeto)} | "{citas.nombra(objeto, texto)}"'
        for objeto in objetos
        if entrecomillar(objeto) not in dichos
    ]


def _respaldo(propuesta, plano):
    """La frase del texto que cuenta esa acción con ese objeto, o None."""
    objeto, accion = propuesta["objeto"], propuesta["accion"]
    cita = citas.citada(propuesta["cita"], plano)
    # se usa algo si la frase dice «con la llave», no si «con» habla de otra cosa
    dice = ACCION.get(accion, r"\bcon (\w+ ){0,2}" + re.escape(objeto.split()[-1][:5]))
    if not cita or accion == "nada" or not re.search(dice, cita, re.IGNORECASE):
        return None
    breve = citas.nombra(objeto, cita)
    if not breve:
        return None
    if accion != "usa" and re.search(r"\bhab[ií]an? (\w+ )?" + ACCION[accion][2:], cita, re.IGNORECASE):
        return None  # «había quemado las cartas» no ocurre ahora
    return breve if re.search(dice, breve, re.IGNORECASE) and citas.citada(breve, plano) else cita


def _hecho(propuesta, cita):
    """La acción en lenguaje .ghost, o None si a la entrega le falta quién lo recibe."""
    accion, receptor = propuesta["accion"], propuesta["receptor"]
    quien, objeto = entrecomillar(propuesta["personaje"]), entrecomillar(propuesta["objeto"])
    if accion == "destruye":
        return f"destruye {objeto}"
    if accion == "da":
        if receptor in (None, propuesta["personaje"]):
            return None
        return f"da {quien} {objeto} a {entrecomillar(receptor)}"
    se_lo_quita = accion == "coge" and re.search(SE_LO_QUITA, cita, re.IGNORECASE)
    return f"{accion} {quien} {objeto}" + (' porque "se lo quita a otro"' if se_lo_quita else "")
