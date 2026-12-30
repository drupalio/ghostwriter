"""El armazón de un libro largo: su gente, sus sitios y lo que se oculta, antes de pensar qué pasa.

Con veinte escenas de una vez, el modelo hacía un libro de dos personas que se preguntan cosas en cuatro habitaciones. Los
capítulos los traza luego `capitulos.py`, y las escenas, una a una, `escaleta.py`.
"""

from __future__ import annotations

import json
import re

from ghostwriter.escritor.novela.entonces import anos_de
from ghostwriter.escritor.novela.nombres import de_pila, fichas_de, plano
from ghostwriter.escritor.novela.textos import DE_LAS_FICHAS, EJEMPLO, PLAN, QUIEN, reparto
from ghostwriter.ia.esquemas import TXT, justas, lista, obj

GENTE, SITIOS = 3, 2.5  # escenas por cada persona y por cada sitio
SECRETOS, PREGUNTAS, AUSENTES = (3, 6), (2, 4), 4
_PERSONA = PLAN["properties"]["personajes"]["items"]
# Los años los resta el programa: a una jefa de cuarenta y dos, el modelo la hizo nacer dos años antes del libro
_CON_SU_EDAD = obj(**{{"nace": "edad"}.get(clave, clave): forma for clave, forma in _PERSONA["properties"].items()})
_EN_ESTE = {
    "titulo": EJEMPLO["titulo"],
    "mundo": EJEMPLO["mundo"],
    "empieza": "2024-11-02",
    "personajes": [
        {
            "nombre": "Elena",
            "edad": 34,
            "quien_es": "traductora que vuelve al pueblo tras nueve años",
            "deseo": "saber quién le escribió",
            "miedo": "parecerse a su padre",
        },
        {
            "nombre": "Marcos",
            "edad": 66,
            "quien_es": "padre de Elena, viudo, terco",
            "deseo": "que su hija no se vaya otra vez",
            "miedo": "quedarse solo",
        },
    ],
    "ausentes": [
        {"nombre": "Julia", "nace": 1960, "quien_es": "madre de Elena, muerta en 2015", "deseo": "", "miedo": ""}
    ],
    **{clave: que for clave, que in EJEMPLO.items() if clave not in ("titulo", "mundo", "personajes", "capitulos")},
}
PLANEA = f"""Eres {QUIEN} que prepara {{clase}} antes de escribir. Devuelve en JSON quién sale, dónde pasa y qué se oculta. Lo que pasa en cada
capítulo se piensa después.
{DE_LAS_FICHAS}- «empieza»: el día en que empieza el libro, AAAA-MM-DD.
- «personajes»: los que salen en las escenas. El primero, el protagonista. Alguno quiere lo contrario que él y puede impedírselo; y no todos
  tienen que ver con el pasado: inventa los que hagan falta. «edad»: los años que tiene el día en que
  empieza. «ausentes»: quien ha muerto, se fue hace años o solo se nombra; de ellos, el año en que nacen.
- Todos tienen nombre de persona, también los niños: ni «Hijo», ni «Alcalde», ni «Testigo».
- «lugares»: que no se parezcan entre sí. También donde se junta gente, donde se trabaja y al aire libre.
- «secretos»: algo que unos saben y otros no, y que se acaba sabiendo. Lo que se descubre por partes son varios: que hubo un robo es uno,
  y quién lo hizo, otro. En el orden en que se van a saber: el último es el que cambia lo que se creía. «lo_saben_al_empezar»: quién lo sabe ya.
- «preguntas»: lo que el lector se pregunta mientras lee. La última es la que decide el final.
- «objetos»: tres o cuatro, que se puedan llevar encima y sirvan para algo. Empiezan con alguien («lo_tiene») o en un lugar («esta_en»); el otro campo, en "".
{{reglas}}

Ejemplo de la forma, de un libro mucho más corto:
{json.dumps(_EN_ESTE, ensure_ascii=False)}"""
# De los que el modelo pone de nombre cuando la idea no lo dice
PAPELES = set(
    "niño niña hijo hija bebé madre padre abuelo abuela hermano hermana testigo alcalde alcaldesa cura médico médica guardia policía "
    "desconocido desconocida extraño extraña anciano anciana viejo vieja vecino vecina viajante viajero viajera maestro maestra "
    "dueño dueña jefe jefa hombre mujer joven patrón patrona capataz marido esposo esposa viudo viuda tío tía".split()
)
BAUTIZA = """Pones nombre a los personajes de un libro que todavía no lo tienen. Un nombre de pila para cada uno, en una palabra, propio de su
época y de su país, y distinto de los que ya hay. Devuelve solo los nombres, en JSON."""


ANADE = """Añades personajes a un libro que tiene pocos. Son personas que están allí esos días, con nombre y con una razón propia para ayudar al
protagonista o para estorbarle. Ninguna ha muerto ni ha desaparecido, y ninguna repite el papel de otra. Devuelve solo las nuevas, en JSON."""


BASTA = 3  # palabras de la idea que cuentan quién es alguien
NO_LO_DICEN = "y|e|o|u|a|en|con|de|pero|cuando|donde|mientras|aunque|porque|si|no|ni|ya|se|le|lo"
SIGUE = r"(?:, (?:que|de|hij[oa]|viud[oa]|herman[oa]|niet[oa]|padre|madre|dueñ[oa]|antes|ahora) [^,.;:]+)"  # «…, viuda de uno de los once»
DECIDE = "¿Cuál de estas preguntas se responde en las últimas páginas, porque decide cómo acaba el libro?"
ELIGE = "Eres editor de novelas. Lees la idea de un libro y ordenas lo que se pregunta el lector. Responde solo con la letra."


def esquema(suyo, idea):
    """La forma del armazón, para las escenas que se piden."""
    capitulos, escenas = reparto(idea.escenas)
    total, campos = capitulos * escenas, suyo["properties"]
    return obj(
        titulo=TXT,
        mundo=TXT,
        empieza=TXT,
        personajes=_entre(_CON_SU_EDAD, total // GENTE),
        ausentes=lista(_PERSONA, AUSENTES),
        relaciones=campos["relaciones"],
        lugares=_entre(campos["lugares"]["items"], int(total // SITIOS)),
        antes_del_libro=campos["antes_del_libro"],
        secretos=_entre(campos["secretos"]["items"], *SECRETOS),
        preguntas=_entre(campos["preguntas"]["items"], *PREGUNTAS),
        objetos=lista(campos["objetos"]["items"], 4),
        no_cambia=campos["no_cambia"],
    )


def cerrar(armazon, idea, modelo):
    """El armazón con las fichas de cualquier plan: con su gente, su año de nacimiento y un nombre de persona cada uno; quien sale en la
    idea, contado como en ella; y la última pregunta, la que decide el final."""
    armazon = _sin_los_muertos(_sin_repetidos(con_nombre_de_pila(armazon)), idea.entera, modelo)
    armazon = _como_los_cuenta_el_autor(con_nombre_de_pila(_con_mas_gente(armazon, idea, modelo)), idea.entera)
    return bautizar(_con_su_final(armazon, idea.entera, modelo), modelo)


def _como_los_cuenta_el_autor(armazon, idea):
    """«Mateo, el velador, que entonces era un muchacho», y no «antiguo ayudante, vive en la periferia»."""
    gente = [{**ficha, "quien_es": _dicho_de(ficha, idea)} for ficha in fichas_de(armazon, "personajes")]
    return {**armazon, "personajes": gente}


def _dicho_de(ficha, idea):
    """Lo que la idea dice de alguien detrás de su nombre; si no dice casi nada, lo que ha puesto el modelo."""
    dicho = re.search(
        rf"\b{re.escape(str(ficha.get('nombre')))}, ((?!(?:{NO_LO_DICEN})\b)[a-záéíóúñ][^,.;:]+{SIGUE}*)", idea
    )
    if not dicho or len(dicho[1].split()) < BASTA:
        return ficha.get("quien_es")
    return f"{ficha.get('quien_es')}, {dicho[1]}" if dicho[1].startswith("que ") else dicho[1]


def _con_su_final(armazon, idea, modelo):
    """La de qué pone Julia en el informe iba la primera, y se respondía a mitad del libro."""
    preguntas = fichas_de(armazon, "preguntas")
    if len(preguntas) < 2:
        return armazon
    cual = modelo.cual(DECIDE, f"LA IDEA DEL LIBRO:\n{idea}", [str(una.get("pregunta")) for una in preguntas], ELIGE)
    return {**armazon, "preguntas": [una for una in preguntas if una is not preguntas[cual]] + [preguntas[cual]]}


def _con_mas_gente(armazon, idea, modelo):
    """Al quitar a los ausentes, a veces quedan tres para veinte escenas."""
    hay = [*fichas_de(armazon, "personajes"), *fichas_de(armazon, "ausentes")]
    capitulos, escenas = reparto(idea.escenas)
    faltan = capitulos * escenas // GENTE - len(armazon["personajes"])
    if faltan <= 0:
        return armazon
    pide = f"LA IDEA DEL AUTOR: {idea.entera}\n\nLOS QUE YA HAY:\n" + "\n".join(
        f"- {ficha.get('nombre')}: {ficha.get('quien_es')}" for ficha in hay
    )
    mensajes = [{"role": "system", "content": ANADE}, {"role": "user", "content": f"{pide}\n\nAñade {faltan}."}]
    nuevos = fichas_de(modelo.datos(mensajes, obj(personajes=justas(_CON_SU_EDAD, faltan)), 150 * faltan), "personajes")
    ya = {plano(ficha.get("nombre")) for ficha in hay}
    ano = _cuando_empieza(armazon)
    nuevos = [_nacido(ficha, ano) for ficha in nuevos if plano(ficha.get("nombre")) not in ya]
    return {**armazon, "personajes": [*armazon["personajes"], *nuevos]}


def _sin_repetidos(armazon):
    """Nadie a la vez en escena y ausente. Si lo está, es que falta."""
    ano = _cuando_empieza(armazon)
    faltan = {plano(ficha.get("nombre")) for ficha in fichas_de(armazon, "ausentes")}
    el, *otros = fichas_de(armazon, "personajes")
    gente = [el, *(ficha for ficha in otros if plano(ficha.get("nombre")) not in faltan)]
    ausentes = [
        ficha for ficha in fichas_de(armazon, "ausentes") if plano(ficha.get("nombre")) != plano(el.get("nombre"))
    ]
    return {**armazon, "personajes": [_nacido(ficha, ano) for ficha in gente], "ausentes": ausentes}


def _sin_los_muertos(armazon, idea, modelo):
    """Don Hilario había muerto antes del libro, y en la quinta escena cobraba en el muelle."""
    el, *otros = armazon["personajes"]
    muertos = [ficha for ficha in otros if modelo.ya_habia_muerto(ficha.get("nombre"), ficha.get("quien_es"), idea)]
    vivos = [ficha for ficha in otros if ficha not in muertos]
    return {**armazon, "personajes": [el, *vivos], "ausentes": [*armazon["ausentes"], *muertos]}


def _cuando_empieza(armazon):
    return next(iter(anos_de(armazon.get("empieza"))), None)


def _nacido(ficha, ano):
    edad = ficha.get("edad")
    return {**{dato: que for dato, que in ficha.items() if dato != "edad"}, "nace": ano - edad if ano and edad else 0}


def bautizar(plan, modelo):
    """Con un nombre de persona para quien se llama «Niño» o «Testigo»."""
    todos = [*fichas_de(plan, "personajes"), *fichas_de(plan, "ausentes")]
    sin_nombre = {ficha["nombre"]: ficha for ficha in todos if _es_un_papel(ficha.get("nombre"))}
    if not sin_nombre:
        return plan
    pide = (
        f"YA HAY: {', '.join(str(ficha.get('nombre')) for ficha in todos if ficha.get('nombre') not in sin_nombre)}.\n\n"
        + "\n".join(
            f"- {n}, que nació en {ficha.get('nace')}: {ficha.get('quien_es')}" for n, ficha in sin_nombre.items()
        )
    )
    mensajes = [{"role": "system", "content": BAUTIZA}, {"role": "user", "content": pide}]
    nombres = modelo.datos(mensajes, obj(**{papel: TXT for papel in sin_nombre}), 200)
    dicho = json.dumps(plan, ensure_ascii=False)
    usados = {plano(ficha.get("nombre")) for ficha in todos}
    for papel in sin_nombre:
        nombre = de_pila(nombres.get(papel))
        if nombre and plano(nombre) not in usados:
            usados.add(plano(nombre))
            dicho = _cambiado(dicho, papel, nombre)
    return json.loads(dicho)


def con_nombre_de_pila(plan):
    """Un nombre, sin mote ni tratamiento. De «Mateo 'El Mudo'», si entraba en una escena, no se sabía que estaba en ella."""
    todos = [str(uno.get("nombre") or "") for clase in ("personajes", "ausentes") for uno in fichas_de(plan, clase)]
    dicho = json.dumps(plan, ensure_ascii=False)
    for nombre in todos:
        corto = de_pila(nombre)
        if corto and corto != nombre and corto not in todos and [*map(de_pila, todos)].count(corto) == 1:
            dicho = dicho.replace(json.dumps(nombre, ensure_ascii=False)[1:-1], corto)
    return json.loads(dicho)


def _es_un_papel(nombre):
    return str(nombre or "").casefold() in PAPELES


def _cambiado(dicho, papel, nombre):
    """«la ropa del Niño» pasa a «la ropa de Mateo»."""
    dicho = re.sub(rf"\b([Dd]|[Aa])(?:el|l) {papel}\b", lambda m: ("de " if m[1] in "dD" else "a ") + nombre, dicho)
    return re.sub(rf"\b(?:(?:el|la|un|una) )?{papel}\b", nombre, dicho)


def _entre(ficha, menos, mas=None):
    return {**lista(ficha, mas or menos * 2), "minItems": menos}
