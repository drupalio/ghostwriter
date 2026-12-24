"""Qué clase de palabra es cada una, sin diccionario: las que son siempre las mismas, por lista; las demás, por cómo
acaban y por lo que tienen al lado.

Es una aproximación y se equivoca con algunas (un presente que también es un nombre: «abre la marcha»). Para una cadena
basta con que se equivoque siempre igual: compara textos entre sí, no hace análisis sintáctico.
"""

from __future__ import annotations

LISTAS = {
    "ART": "el la los las un una unos unas al del lo",
    "DET": """mi mis tu tus su sus nuestro nuestra nuestros nuestras este esta estos estas ese esa esos esas aquel
        aquella aquellos aquellas cada todo toda todos todas algún alguna algunos algunas ningún ninguna otro otra otros
        otras mucho mucha muchos muchas poco poca pocos pocas varios varias cualquier ambos ambas tanto tanta tantos
        tantas demás mismo misma mismos mismas cierto cierta""",
    "PREP": """a ante bajo con contra de desde durante en entre hacia hasta mediante para por según sin sobre tras""",
    "CONJ": "y e o u ni pero sino mas",
    "SUB": "que cuando si porque aunque mientras como pues conque apenas",
    "REL": "quien quienes cuyo cuya cuyos cuyas cual cuales donde adonde cuanto",
    "INT": "qué quién quiénes cuál cuáles cómo cuándo dónde adónde cuánto cuánta cuántos cuántas",
    "PRON": """yo tú él ella ello nosotros nosotras vosotros vosotras ellos ellas usted ustedes mí ti sí conmigo contigo
        consigo esto eso aquello algo alguien nada nadie ninguno uno éste ésta ése ésa aquél""",
    "CLIT": "me te se nos os le les",
    "NEG": "no nunca jamás tampoco",
    "ADV": """ya más menos muy tan también todavía aún así entonces después antes luego siempre casi solo sólo bien mal
        aquí allí ahí allá acá ahora hoy ayer mañana tarde temprano pronto cerca lejos dentro fuera arriba abajo encima
        debajo delante detrás quizá quizás apenas además incluso acaso repente despacio deprisa""",
    "NUM": """dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince veinte treinta cuarenta
        cincuenta cien ciento mil primero primera segundo segunda tercero tercera""",
    "AUX": """es son era eran fue fueron ser sido siendo soy eres somos sea sean será serán sería fuera está están estaba
        estaban estuvo estuvieron estar estando estoy estás estamos esté estén ha han había habían hubo haber habiendo he
        has hemos hay haya hayan habrá habría hubiera hubiese""",
    "VPAS": """dijo hizo vio dio tuvo puso quiso pudo supo vino trajo anduvo cayó oyó leyó dijeron hicieron vieron dieron
        tuvieron pusieron quisieron pudieron supieron vinieron trajeron fui hice dije tuve puse quise pude supe vine vi
        di traje""",
    "VIMP": "iba iban íbamos veía veían",
    "VPRE": """dice hace ve da tiene pone quiere puede sabe viene trae va van dicen hacen ven dan tienen ponen quieren
        pueden saben vienen voy sé tengo quiero puedo digo hago veo doy debe deben parece parecen sigue siguen""",
}
CLASE = {palabra: clase for clase, palabras in LISTAS.items() for palabra in palabras.split()}
NO_SON_VERBO = set(
    """día días tía tías vía vías alegría compañía todavía policía energía fantasía melancolía mayoría cercanía lejanía
    librería panadería tubería garantía poesía bahía guía sangría utopía sequía café pie fe té sofá mamá papá allá quizá
    acá jamás además detrás atrás través lado estado pasado sentido ruido vestido marido partido sonido apellido
    soldado cuidado mercado pecado tejado sábado hogar lugar mar altar bar azúcar par mujer ayer taller alquiler alfiler
    lápiz porvenir""".split()
)
TERMINA = (  # en orden: gana la primera que encaja
    ("ADV", ("mente",), 7),
    ("VSUB", ("iera", "ieran", "ieras", "iese", "iesen", "iéramos"), 6),
    ("GER", ("ando", "iendo", "yendo", "ándose", "iéndose", "ándolo", "iéndolo"), 5),
    ("VIMP", ("aba", "aban", "abas", "ábamos", "ía", "ían", "ías", "íamos"), 4),
    ("VPAS", ("aron", "ieron", "yeron", "aste", "iste", "ó"), 3),
    ("VPRE", ("amos", "emos", "imos", "áis", "éis"), 5),
    ("VFUT", ("ará", "erá", "irá", "arán", "erán", "irán", "aría", "ería", "iría", "aré", "eré", "iré"), 5),
    ("VPAS", ("é", "í"), 3),
    ("INF", ("ar", "er", "ir", "ír", "arse", "erse", "irse", "arlo", "erlo", "irlo", "arle", "erle"), 3),
    ("PART", ("ado", "ada", "ados", "adas", "ido", "ida", "idos", "idas"), 5),
)
VERBOS = {"VPAS", "VIMP", "VPRE", "VFUT", "VSUB", "AUX"}
CON_PESO = VERBOS | {"NOM", "PROP", "INF", "PART", "GER", "ADV", "NUM", "PRON"}  # las que dicen algo por sí solas
PIDEN_VERBO = {"que", "cuando", "si", "porque", "aunque", "mientras"}
COMPARAN = {"más", "menos", "mayor", "menor", "mejor", "peor", "antes", "igual"}
ARTICULOS = {"el": "o", "un": "o", "la": "a", "una": "a", "los": "os", "unos": "os", "las": "as", "unas": "as"}
ANTES_DE_VERBO = {"CLIT", "NEG", "PRON", "PROP"}
SIGNOS = {"…": ".", "“": "«", "”": "»"}


def etiquetar(fichas):
    """La clase de cada ficha. Los signos son su propia clase."""
    clases = []
    for i, ficha in enumerate(fichas):
        clases.append(clase(ficha, clases[-1] if clases else None, fichas[i + 1] if i + 1 < len(fichas) else ""))
    return clases


def clase(ficha, antes=None, despues=""):
    """La clase de una ficha, con la clase de la de antes y la ficha de después."""
    if not ficha[0].isalnum():
        return SIGNOS.get(ficha, ficha)
    if ficha[0].isdigit():
        return "NUM"
    palabra = ficha.lower()
    if palabra in ("la", "lo", "los", "las") and _parece_verbo(despues.lower()):
        return "CLIT"  # «la miró», y no «la mesa»
    if palabra in CLASE:
        return CLASE[palabra]
    if ficha[0].isupper():
        return "PROP"
    if palabra not in NO_SON_VERBO:
        for suya, finales, minimo in TERMINA:
            if len(palabra) >= minimo and palabra.endswith(finales):
                return suya
    if antes in ANTES_DE_VERBO and palabra.endswith(("a", "e", "an", "en", "o")):
        return "VPRE"
    return "NOM"


def _parece_verbo(palabra):
    if palabra in CLASE:
        return CLASE[palabra] in VERBOS
    if palabra in NO_SON_VERBO:
        return False
    return any(
        suya in VERBOS and len(palabra) >= minimo and palabra.endswith(finales) for suya, finales, minimo in TERMINA
    )


def completa(fichas, clases):
    """¿Hay un verbo para la oración y otro para cada «que», «cuando», «si»…? Sin contar «más alto que él»."""
    piden = 1
    for i, ficha in enumerate(fichas):
        compara = ficha == "que" and COMPARAN & set(fichas[max(0, i - 4) : i])
        piden += ficha in PIDEN_VERBO and not compara
    return sum(clase in VERBOS for clase in clases) >= piden and fichas[-2:-1] not in (["que"], ["—"])


def concuerda(fichas, clases):
    """«La estación estaba llena», y no «lleno». Solo mira lo que se ve sin diccionario: el artículo del sujeto."""
    for i, clase in enumerate(clases[:-1]):
        sigue = fichas[i + 1]
        if clase != "AUX" or i < 2 or clases[i - 2] != "ART" or clases[i + 1] not in ("PART", "NOM"):
            continue
        final = ARTICULOS.get(fichas[i - 2].lower())
        femenino_con_el = fichas[i - 2].lower() == "el" and fichas[i - 1].startswith(("a", "á", "ha", "há"))
        if final and not femenino_con_el and sigue.endswith(("o", "a", "os", "as")) and not sigue.endswith(final):
            return False
    return True


def subordinadas(clases):
    """Cuántas construcciones subordinadas abre una frase."""
    return sum(clase in ("SUB", "REL") for clase in clases)


TU = set("tú te ti tu tus contigo eres estás tienes sabes quieres puedes vas has".split())
USTED = set("usted ustedes señor señora señorita don doña caballero".split())
COLOQUIAL = set(
    """vale oye mira venga hombre joder mierda tío tía pues bah eh vaya anda carajo órale güey chido neta coño jo
    caray hostia flipar currar curro pasta""".split()
)


def registro(fichas):
    """«coloquial», «formal» o «neutro», por el trato y las palabras de confianza."""
    palabras = [ficha.lower() for ficha in fichas if ficha[0].isalpha()]
    cuantas = lambda lista: sum(palabra in lista for palabra in palabras)
    formal, coloquial = 2 * cuantas(USTED), cuantas(TU) + 2 * cuantas(COLOQUIAL)
    if max(formal, coloquial) < max(2, len(palabras) * 0.01) or formal == coloquial:
        return "neutro"
    return "formal" if formal > coloquial else "coloquial"
