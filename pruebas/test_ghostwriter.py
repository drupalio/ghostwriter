from __future__ import annotations

import zipfile
from datetime import date

import pytest
from comun import RAIZ

from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.fechas import DIA
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.vocabulario import SUCESOS
from ghostwriter.manuscrito import anotaciones, citas
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.terminal import principal

# Una historia corta con un fallo de cada tipo: la base de casi todas las pruebas.
RELATO = """historia "La carta de Lima"

personaje Marta nace 1992-05-02
personaje Luis                      # sin fecha de nacimiento, a propósito
personaje Inés

lugar Madrid
lugar Café en Madrid
lugar Piso en Madrid
lugar Parque en Madrid
lugar Lima
lugar Archivo en Lima
viaje Madrid Lima 12h

secreto hermanos "Marta y Luis son hermanos"
secreto soborno "la madre pagó a Luis"
hilo carta "¿Quién envió la carta?"
objeto carta en Piso
relacion Marta "hermana de" Luis

psique Marta miedo "que la abandonen"
psique Marta creencia "la familia no miente"
psique Marta limite "marcharse sin avisar"
psique Luis herida "creció sin saber quién era"
psique Luis deseo "que Marta lo perdone"
vinculo Marta Luis afecto 2 confianza 2
vinculo Luis Marta afecto 3 confianza 1
vinculo Inés Marta afecto 1 confianza -1

escena 1 "El café"
  cuando 2026-05-01 18:00  # no lo dice el texto
  dura 1h
  en Café
  presentes Marta, Luis
  edad Marta 33 | "Mañana cumplo treinta y cuatro"

escena 2 "La cena"
  cuando 2026-05-01 21:00  # no lo dice el texto
  dura 2h
  en Piso
  presentes Marta, Luis, Inés
  revela Marta hermanos a Inés | "Luis es mi hermano"

escena 3 "El cumpleaños"
  cuando 2026-05-02 20:00  # no lo dice el texto
  dura 3h
  en Piso | "Inés aplaudió hasta las once"  # no lo dice el texto
  presentes Marta, Luis, Inés
  edad Marta 34 | "Sopló treinta y cuatro velas"
  edad Luis 40 | "Luis bromeó desde sus cuarenta años"

escena 4 "El archivo"
  cuando 2026-05-03 02:00  # no lo dice el texto
  en Archivo | "A las dos de la madrugada, Inés abrió la puerta del archivo de Lima"
  presentes Inés

escena 5 "La carta"
  cuando 2026-05-03 18:00  # no lo dice el texto
  en Piso  # no lo dice el texto
  presentes Marta
  abre carta | "La carta llevaba años en el cajón"
  muestra carta
  descubre Marta hermanos | "Marta supo por fin que Luis era su hermano"
  edad Marta 36 | "Treinta y seis años sin saberlo"
  emocion Marta "vértigo" 5 | "Treinta y seis años sin saberlo"
  supera Marta creencia "la familia no miente"

escena 6 "El verano"                # salto atrás
  cuando 2001 | "Verano de 2001"
  en Parque
  presentes Marta, Luis
  edad Marta 9 | "Marta tenía nueve años"
  edad Luis 12 | "Luis, doce"

escena 7 "La maleta"                # sin fecha: solo sabemos el orden
  tras 5 como mucho 1d | "Al día siguiente de la carta"
  contradice Marta limite "marcharse sin avisar" | "Marta cerró la maleta"
  en Piso
  presentes Marta

escena 8 "El umbral"
  tras 7 como mucho 3h | "Tres horas después"
  en Archivo | "cruzaba el umbral del archivo de Lima"
  presentes Marta

escena 9 "La confesión"
  cuando 2026-05-10 19:00  # no lo dice el texto
  dura 1h
  en Café | "De vuelta en el café"
  presentes Marta, Luis
  revela Luis soborno a Marta | "Tu madre pagó mi silencio"
  vinculo Marta Luis afecto -2 confianza -3
  emocion Marta "rabia" 4

escena 10 "La llamada"
  cuando 2026-05-10 19:30 | "A las siete y media sonó el teléfono"  # no lo dice el texto
  en Piso | "Luis estaba allí, junto a Inés"
  presentes Luis, Inés
  descubre Inés hermanos | "ella descubrió que él y Marta eran hermanos"

escena 11 "El paseo"
  cuando 2026-05-09 | "la víspera"  # no lo dice el texto
  tras 9 | "Después de aquella confesión"
  en Parque
  presentes Marta

escena 12 "El sueño"
  cuando 2026-05-10 19:15  # no lo dice el texto
  en Archivo | "soñó que volvía al archivo"
  presentes Marta
  intencional lugar "Marta está soñando"
"""
# línea original -> línea corregida, y tipo de error que introduce la original
ERRORES = {
    "conocimiento temprano": ('  revela Marta hermanos a Inés | "Luis es mi hermano"', "", "conocimiento"),
    "madrid-lima en 3 h": ("cuando 2026-05-03 02:00", "cuando 2026-05-03 11:00", "lugar"),
    "edad con nacimiento": ("edad Marta 36", "edad Marta 34", "edad"),
    "edad sin nacimiento": ("edad Luis 12", "edad Luis 15", "edad"),
    "viaje sin fechas": ("tras 7 como mucho 3h", "tras 7 al menos 13h", "lugar"),
    "dos sitios a la vez": ("cuando 2026-05-10 19:30", "cuando 2026-05-10 20:00", "lugar"),
    "orden imposible": ("cuando 2026-05-09", "cuando 2026-05-11", "tiempo"),
}


def corregido(salvo=None):
    t = RELATO
    for nombre, (mal, bien, _) in ERRORES.items():
        assert t.count(mal) == 1, nombre
        if nombre != salvo:
            t = t.replace(mal, bien)
    return t


def nucleo(texto):
    return Nucleo(lectura.leer(texto))


def tipos(texto):
    return [c.regla.tipo for c in nucleo(texto).conflictos]


def test_relato_original():
    n = nucleo(RELATO)
    assert sorted((int(c.regla.escenas[0]), c.regla.tipo) for c in n.conflictos) == [
        (4, "lugar"),
        (5, "conocimiento"),
        (5, "edad"),
        (6, "edad"),
        (8, "lugar"),
        (10, "conocimiento"),
        (10, "lugar"),
        (11, "tiempo"),
    ]
    assert len(n.sin_explicar) == 3 and len(n.intencionales) == 1 and not n.sin_resolver


def test_relato_corregido_sin_falsos_avisos():
    assert tipos(corregido()) == []


@pytest.mark.parametrize("nombre", ERRORES)
def test_cada_error_por_separado(nombre):
    encontrados = tipos(corregido(salvo=nombre))
    assert encontrados and set(encontrados) == {ERRORES[nombre][2]}


BASE = """personaje A nace 2000-02-29
personaje B
lugar X
lugar Y
lugar Z en X
viaje X Y 2h
secreto s "s"
"""


@pytest.mark.parametrize(
    "cuerpo, esperado",
    [
        # cumpleaños en 29 de febrero
        ('escena 1 "a"\n cuando 2026-02-28\n edad A 25', []),
        ('escena 1 "a"\n cuando 2026-02-28\n edad A 26', ["edad"]),
        ('escena 1 "a"\n cuando 2026-03-01\n edad A 26', []),
        # sin fechas no se puede acusar a nadie
        ('escena 1 "a"\n en X\n presentes A\nescena 2 "b"\n en Y\n presentes A', []),
        # un sitio dentro de otro no es otro sitio
        (
            'escena 1 "a"\n cuando 2026-01-01 10:00\n dura 1h\n en X\n presentes A\n'
            'escena 2 "b"\n cuando 2026-01-01 10:30\n en Z\n presentes A',
            [],
        ),
        # llegar justo a tiempo vale; un minuto antes, no
        (
            'escena 1 "a"\n cuando 2026-01-01 10:00\n en X\n presentes A\n'
            'escena 2 "b"\n cuando 2026-01-01 12:00\n en Y\n presentes A',
            [],
        ),
        (
            'escena 1 "a"\n cuando 2026-01-01 10:00\n en X\n presentes A\n'
            'escena 2 "b"\n cuando 2026-01-01 11:59\n en Y\n presentes A',
            ["lugar"],
        ),
        # ciclo de orden sin ninguna fecha
        ('escena 1 "a"\n tras 2\nescena 2 "b"\n tras 1', ["tiempo"]),
        # el orden dentro de la escena cuenta
        ('escena 1 "a"\n descubre A s\n menciona A s', []),
        ('escena 1 "a"\n menciona A s\n descubre A s', ["conocimiento"]),
        # enterarse porque te lo cuentan en la misma escena
        ('escena 1 "a"\n revela B s a A\n descubre A s', []),
        ('escena 1 "a"\n menciona A s\n revela B s a A\n descubre A s', ["conocimiento"]),
        # el flashback se narra después pero ocurre antes
        ('escena 1 "a"\n cuando 2026\n menciona A s\nescena 2 "b"\n cuando 2020\n descubre A s', []),
    ],
)
def test_limites(cuerpo, esperado):
    assert tipos(BASE + cuerpo) == esperado


def test_no_consta_no_es_contradiccion():
    n = nucleo(BASE + 'escena 1 "a"\n menciona A s')
    assert not n.conflictos and len(n.sin_explicar) == 1


def test_estado_conoce_quien_sabe_que():
    n = nucleo(corregido())
    sabe = {f[0]: f[3] for f in n.estado("5")}
    assert sabe["Marta"] == []
    assert {f[0]: f[3] for f in n.estado("7")}["Marta"] == ["hermanos"]


@pytest.mark.parametrize(
    "texto, parte",
    [
        ('escena 1 "a"\n en Madri', "línea 2: lugar sin declarar"),
        ('escena 1 "a"\n cuando 2026-02-30', "no existe"),
        ('escena 1 "a"\n tras 9', "escena sin declarar"),
        ('historia "a', "comillas"),
        ('escena 1 "a"\n bailan A', "no entiendo"),
    ],
)
def test_errores_de_lectura(texto, parte):
    with pytest.raises(ErrorGhost, match=parte):
        lectura.leer(texto)


def test_cita_inventada(tmp_path):
    (tmp_path / "m.md").write_text("Hola,\nmundo", encoding="utf-8")
    h = lectura.leer('manuscrito "m.md"\npersonaje A nace 2000 | "Hola, mundo"\npersonaje B nace 2001 | "Adiós"')
    assert [f.cita for f in citas.citas_perdidas(h, tmp_path)] == ["Adiós"]


def test_salida_consola(capsys, tmp_path):
    (tmp_path / "relato.ghost").write_text(RELATO, encoding="utf-8")
    assert principal.main(["revisar", str(tmp_path / "relato.ghost")]) == 1
    assert "[cita]" not in capsys.readouterr().out
    assert principal.main(["estado", str(tmp_path / "relato.ghost"), "99"]) == 2


@pytest.mark.parametrize(
    "relacion, choca",
    [
        ('A "madre de" B', True),
        ('B "hija de" A', True),
        ('B "madre de" A', False),
        ('A "hermana de" B', False),
        ('A "madre adoptiva de" B', False),
    ],
)
def test_parentesco_y_edades(relacion, choca):
    n = nucleo("personaje A nace 2000\npersonaje B nace 1970\nrelacion " + relacion)
    assert bool(n.conflictos) == choca


def test_relacion_consigo_mismo():
    with pytest.raises(ErrorGhost, match="distintos"):
        lectura.leer('personaje A\nrelacion A "odia a" A')


GENTE = 'personaje A\npersonaje B\npsique A miedo "el mar"\nvinculo A B afecto 3\n'


@pytest.mark.parametrize(
    "cuerpo, avisos",
    [
        ('escena 1 "x"\n contradice A miedo "el mar"', 1),
        ('escena 1 "x"\n contradice A miedo "el mar" porque "su hijo se ahoga"', 0),
        ('escena 1 "x"\n supera A miedo "el mar"\nescena 2 "y"\n contradice A miedo "el mar"', 0),
        # lo supera después en la historia, aunque se cuente antes en el libro
        (
            'escena 1 "x"\n cuando 2020\n supera A miedo "el mar"\nescena 2 "y"\n cuando 2010\n contradice A miedo "el mar"',
            1,
        ),
        ('escena 1 "x"\n vinculo A B afecto -2', 1),
        ('escena 1 "x"\n vinculo A B afecto -2 porque "lo traicionó"', 0),
        ('escena 1 "x"\n vinculo A B afecto 1\nescena 2 "y"\n vinculo A B afecto -1', 0),
        ('escena 1 "x"\n vinculo B A afecto -3', 0),
        ('escena 1 "x"\n vinculo A B confianza -3', 0),
    ],
)
def test_cambios_interiores(cuerpo, avisos):
    n = nucleo(GENTE + cuerpo)
    assert len(n.sin_explicar) == avisos and not n.conflictos


@pytest.mark.parametrize(
    "linea",
    [
        "vinculo A B afecto 4",
        "vinculo A A afecto 1",
        "vinculo A B amor 1",
        "vinculo A B afecto 1 afecto 2",
        'emocion A "ira" 3',
        'psique A humor "x"',
        'escena 1 "x"\n supera A miedo "volar"',
        'escena 1 "x"\n emocion A "ira" 9',
    ],
)
def test_interior_mal_escrito(linea):
    with pytest.raises(ErrorGhost):
        lectura.leer(GENTE + linea)


def test_orden_cronologico():
    n = nucleo(
        'escena 1 "a"\n cuando 2020\nescena 2 "b"\nescena 3 "c"\n cuando 2010\nescena 4 "d"\n tras 3 como mucho 1d\n'
        'escena 5 "e"\n tras 6\nescena 6 "f"'
    )
    o = n.cronologia
    assert o.index("3") < o.index("4") < o.index("1") and o.index("6") < o.index("5") and len(o) == 6


FICHAS = """personaje A
personaje B
lugar X
lugar Y
secreto s "el secreto"
hilo h "¿quién fue?"
objeto llave de A
objeto arma
escena 1 "a"
 cuando 2020-01-01
 en X
 presentes A, B
 lector sabe s
 muestra arma
"""
DOS = 'escena 2 "b"\n cuando 2021-01-01\n en Y\n presentes A, B\n'


def _preguntas(cuerpo):
    n = nucleo(FICHAS + cuerpo)
    assert not n.conflictos and not n.sin_resolver
    return len(n.sin_explicar)


@pytest.mark.parametrize(
    "cuerpo, veces",
    [
        (" abre h\n" + DOS + " cierra h", 0),
        (DOS + " cierra h", 1),  # se resuelve lo que nadie planteó
        (" avanza h\n" + DOS + " abre h", 1),
        (' usa A llave porque "x"\n' + DOS + " usa B llave", 1),  # la tiene A
        (" da A llave a B\n" + DOS + " usa B llave", 0),
        (" deja A llave\n" + DOS + " coge B llave", 1),  # se quedó en X
        (" deja A llave en Y\n" + DOS + " coge B llave", 0),
        (" muestra llave\n" + DOS + " coge B llave", 0),  # A está delante
        (" destruye arma\n" + DOS + " usa A arma", 1),
        (" destruye arma\n" + DOS + ' usa A arma porque "la forjan de nuevo"', 0),
        (" destruye arma\n" + DOS.replace("2021", "2010") + " usa A arma", 0),  # salto atrás
        (DOS + " usa A llave", 1),  # aparece justo cuando hace falta
        (DOS + ' sana A "fiebre"', 1),
        (' sufre A "fiebre"\n' + DOS + ' sana A "fiebre"', 0),
        (" presenta A\n" + DOS + " presenta B", 1),  # B ya salía en la 1
        (" presenta A\n presenta B\n" + DOS, 0),
    ],
)
def test_preguntas_de_trama(cuerpo, veces):
    assert _preguntas(cuerpo) == veces


@pytest.mark.parametrize(
    "cuerpo, sin_explicar, abiertos",
    [
        (' lector necesita s\nescena 2 "b"\n revela A s a B', 1, 0),
        (' revela A s a B\nescena 2 "b"\n lector necesita s', 0, 0),
        (' revela A s a B\n lector ignora s\nescena 2 "b"\n lector necesita s', 1, 1),
        (" menciona A s", 0, 1),
        (' menciona A s\nescena 2 "b"\n lector sabe s', 1, 0),
        (" menciona A s\n lector ignora s", 0, 1),
        (" lector pista s", 0, 1),
    ],
)
def test_lo_que_sabe_el_lector(cuerpo, sin_explicar, abiertos):
    n = nucleo('personaje A\npersonaje B\nsecreto s "el secreto"\nsabe A s\nescena 1 "a"\n' + cuerpo)
    assert (len(n.sin_explicar), len(n.abiertos)) == (sin_explicar, abiertos)


def test_hilos_abiertos():
    abiertos = lambda t: len(nucleo(t).abiertos)
    assert abiertos('hilo h "x"\nescena 1 "a"\n abre h') == 1
    assert abiertos('hilo h "x"\nescena 1 "a"') == 1
    assert abiertos('hilo h "x" abierto "sigue en el tomo 2"\nescena 1 "a"\n abre h') == 0
    assert abiertos('hilo h "x"\nescena 1 "a"\n abre h\n cierra h\nescena 2 "b"\n abre h') == 1
    assert abiertos('hilo h "x"\n') == 0


MUERTE = 'personaje A\nescena 1 "a"\n cuando 2020\n presentes A\n muere A\nescena 2 "b"\n presentes A\n'


@pytest.mark.parametrize(
    "cola, choca",
    [
        ("", False),  # sin fecha: puede ser un salto atrás
        (" cuando 2010", False),
        (" tras 1", True),
        (" cuando 2021", True),
        (' cuando 2021\n intencional vida "es un fantasma"', False),
        (" tras 1\n muere A", True),
    ],
)
def test_muertos(cola, choca):
    n = nucleo(MUERTE + cola)
    assert [c.regla.tipo for c in n.conflictos] == ["vida"] * choca and not n.sin_resolver


def test_situacion_al_empezar():
    n = nucleo(FICHAS + ' abre h\n sufre B "cojera"\n da A llave a B\n muere A\n' + 'escena 2 "b"\n tras 1\n cierra h')
    assert n.lector["1"] == {"sabe": [], "hilos": []} and n.lector["2"] == {"sabe": ["s"], "hilos": ["h"]}
    assert n.situacion["2"] == {
        "A": {"lleva": [], "sufre": [], "muerto": "1"},
        "B": {"lleva": ["llave"], "sufre": ["cojera"], "muerto": None},
    }


@pytest.mark.parametrize(
    "linea",
    [
        "abre x",
        "lector duda s",
        "da A llave B",
        "deja A llave en Z",
        "usa A",
        'cierra h porque "x"',
        "muere C",
        "sufre A",
    ],
)
def test_trama_mal_escrita(linea):
    with pytest.raises(ErrorGhost):
        lectura.leer(FICHAS + " " + linea)


MUNDO = """personaje A
personaje B
suceso magia "usa magia"
suceso olvido "pierde un recuerdo"
suceso ruina "lo pierde todo"
suceso amuleto "lleva el amuleto"
regla magia causa olvido
regla olvido puede ruina
regla amuleto impide olvido
"""


@pytest.mark.parametrize(
    "cuerpo, sin_explicar, abiertos",
    [
        ("ocurre magia A", 0, 1),
        ("ocurre magia A\\ocurre olvido A", 0, 0),
        ("ocurre magia A\\ocurre olvido B", 1, 1),  # le pasa a otro
        ("ocurre magia A\\ocurre olvido", 0, 0),
        ("ocurre magia A;ocurre olvido A", 0, 0),
        ('ocurre magia A\\evita olvido A porque "un conjuro"', 0, 0),
        ("ocurre olvido A", 1, 0),  # efecto sin causa
        ('ocurre olvido A porque "un golpe"', 0, 0),
        ("ocurre amuleto A\\ocurre magia A", 0, 0),  # impedido: no se espera
        ("ocurre amuleto A\\ocurre magia A\\ocurre olvido A", 1, 0),
        ("ocurre amuleto A\\evita amuleto A\\ocurre magia A", 0, 1),
        ("ocurre magia A\\ocurre olvido A\\ocurre magia A", 0, 1),  # cada vez cuesta
    ],
)
def test_reglas_del_mundo(cuerpo, sin_explicar, abiertos):
    t = MUNDO + "".join(
        f'escena {i} "e"\n ' + x.replace(";", "\n ") + "\n" for i, x in enumerate(cuerpo.split("\\"), 1)
    )
    n = nucleo(t)
    assert (len(n.sin_explicar), len(n.abiertos)) == (sin_explicar, abiertos)


def test_predicciones_encadenadas():
    n = nucleo(MUNDO + 'escena 1 "a"\n ocurre magia A\nescena 2 "b"\n ocurre olvido A')
    ver = lambda i: [(p["suceso"], p["quien"], p["seguro"], p["paso"]) for p in n.momentos[i]["predicciones"]]
    assert ver(0) == [] and ver(1) == [("olvido", "A", True, 1), ("ruina", "A", False, 2)]
    assert ver(2) == [("ruina", "A", False, 1)] and not n.abiertos


def test_reglas_con_dos_causas_y_en_circulo():
    t = """personaje A
suceso a "a"
suceso b "b"
suceso c "c"
regla a y b causa c
regla c causa a
regla a puede b
escena 1 "x"
 ocurre a A
escena 2 "y"
 ocurre b
"""
    n = nucleo(t)
    assert [p["suceso"] for p in n.momentos[1]["predicciones"]] == ["b", "c"]
    assert [p["suceso"] for p in n.momentos[2]["predicciones"]] == ["c"]


def test_reglas_opuestas():
    assert len(nucleo(MUNDO + 'regla magia impide olvido\nescena 1 "a"').sin_explicar) == 1


@pytest.mark.parametrize(
    "linea",
    [
        "regla magia causa magia",
        "regla magia olvido",
        "regla magia causa nada",
        "regla magia o ruina causa olvido",
        "regla causa olvido",
    ],
)
def test_regla_mal_escrita(linea):
    with pytest.raises(ErrorGhost):
        lectura.leer(MUNDO + linea)


def test_no_predice_como_posible_lo_que_ya_paso():
    n = nucleo("""suceso a "A"
suceso b "B"
regla a puede b
escena 1 "a"
  ocurre b
escena 2 "b"
  ocurre a
""")
    assert n.momentos[-1]["predicciones"] == []


def test_ejemplo_completo():
    """valdemora.ghost usa todas las órdenes y solo avisa de sus tres fallos puestos a propósito."""
    texto, origen = anotaciones.combinar(
        (RAIZ / "valdemora.ghost").read_text(encoding="utf-8"), (RAIZ / "valdemora.md").read_text(encoding="utf-8")
    )
    assert len(origen) > 10  # las escenas 1 y 2 se anotan dentro del texto
    usadas = {linea.split()[0] for linea in texto.splitlines() if linea.strip() and not linea.lstrip().startswith("#")}
    ordenes = {
        "historia",
        "manuscrito",
        "personaje",
        "lugar",
        "viaje",
        "secreto",
        "sabe",
        "dato",
        "relacion",
        "escena",
        "cuando",
        "dura",
        "dia",
        "cambia",
        "tras",
        "en",
        "presentes",
        "edad",
        "descubre",
        "menciona",
        "revela",
        "intencional",
        "pendiente",
        "psique",
        "vinculo",
        "emocion",
        "supera",
        "contradice",
        "hilo",
        "objeto",
        "suceso",
        "regla",
        "capitulo",
        "soliloquio",
        "aparte",
        *SUCESOS,
    }
    assert ordenes <= usadas
    h = lectura.leer(texto)
    n = Nucleo(h)
    assert [(c.regla.tipo, sorted(c.regla.escenas)) for c in n.conflictos] == [("lugar", ["23", "24"])]
    assert len(n.sin_explicar) == 2 and len(n.intencionales) == 2 and not n.sin_resolver
    assert citas.citas_perdidas(h, RAIZ) == []


def test_capitulos_agrupan_escenas():
    h = lectura.leer('escena 0 "Prólogo"\ncapitulo "Uno"\nescena 1 "a"\nescena 2 "b"\ncapitulo "Dos"\nescena 3 "c"\n')
    assert [(e.id, e.capitulo) for e in h.escenas.values()] == [("0", None), ("1", "Uno"), ("2", "Uno"), ("3", "Dos")]
    with pytest.raises(ErrorGhost, match="después de «capitulo» va una escena"):
        lectura.leer('capitulo "Uno"\npersonaje A\nescena 1 "a"')
    with pytest.raises(ErrorGhost, match="no tiene escenas"):
        lectura.leer('escena 1 "a"\ncapitulo "Uno"')


def test_soliloquios_y_apartes():
    base = """personaje Elena
personaje Rosa
secreto venta "Julián quiere vender la casa"
escena 1 "a"
cuando 2025-01-01 10:00
presentes Elena
descubre Elena venta
soliloquio Elena venta
escena 2 "b"
cuando 2025-01-02 10:00
presentes Elena, Rosa
aparte Elena venta
"""
    n = Nucleo(lectura.leer(base))
    assert not n.conflictos and not n.sin_explicar
    assert n.lector["2"]["sabe"] == ["venta"]  # el lector lo oye, aunque nadie más lo oiga
    # Quien no lo oyó no puede saberlo: el aviso dice que solo se dijo a solas.
    n = Nucleo(lectura.leer(base + 'escena 3 "c"\ncuando 2025-01-03 10:00\npresentes Rosa\nmenciona Rosa venta\n'))
    assert [t for t, _ in n.sin_explicar] == [
        "Rosa habla de «Julián quiere vender la casa» en la escena 3, pero no consta cómo lo supo; "
        "Elena solo lo dijo en un aparte en la escena 2, y nadie lo oyó"
    ]
    # Un soliloquio con gente delante es un aparte; un aparte sin nadie, un soliloquio.
    n = Nucleo(
        lectura.leer(
            base.replace("presentes Elena\n", "presentes Elena, Rosa\n", 1).replace(
                "presentes Elena, Rosa\naparte", "presentes Elena\naparte"
            )
        )
    )
    textos = [t for t, _ in n.sin_explicar]
    assert any("habla para sí en la escena 1, pero está Rosa" in t for t in textos)
    assert any("dice un aparte en la escena 2, pero no hay nadie más" in t for t in textos)
    with pytest.raises(ErrorGhost, match=r"soliloquio PERSONAJE \[SECRETO\]"):
        lectura.leer('personaje A\nescena 1 "a"\nsoliloquio A b c')


def test_trasfondo_cuenta_para_el_tiempo_y_los_objetos_pero_no_para_el_lector():
    t = """historia "x"
personaje Ana
personaje Luis
lugar Casa
secreto deuda "Luis debe dinero"
objeto reloj de Luis
sabe Luis deuda
trasfondo empeño "Luis empeña el reloj"
  cuando 2001-05-01
  presentes Luis
  deja Luis reloj porque "lo empeña"
  revela Luis deuda a Ana
escena 1 "Uno"
  cuando 2020-01-01
  en Casa
  presentes Ana, Luis
  menciona Ana deuda
"""
    n = Nucleo(lectura.leer(t))
    assert not n.conflictos and list(n.libro.escenas) == ["1"] and "empeño" in n.historia.escenas
    assert n.situacion["1"]["Luis"]["lleva"] == []  # el reloj se quedó en la casa de empeños
    assert not n.sin_explicar  # Ana lo sabe por el trasfondo
    assert n.lector["1"]["sabe"] == []  # pero el lector no lo ha vivido
    assert any("nunca se entera" in x for x, _ in n.abiertos)


def test_trasfondo_pide_fecha_y_no_toca_al_lector():
    base = 'historia "x"\npersonaje Ana\nsecreto s "algo"\nhilo h "¿qué?"\n'
    with pytest.raises(ErrorGhost, match="necesita «cuando» o «tras»"):
        lectura.leer(base + 'trasfondo antes "Pasó"\n  presentes Ana\n')
    with pytest.raises(ErrorGhost, match="no va en un trasfondo"):
        lectura.leer(base + 'trasfondo antes "Pasó"\n  cuando 2000\n  abre h\n')
    with pytest.raises(ErrorGhost, match="se nombra con letras"):
        lectura.leer(base + 'trasfondo 7 "Pasó"\n  cuando 2000\n')


def test_sabe_desde_una_fecha():
    t = """historia "x"
personaje Ana
personaje Luis
secreto s "algo"
sabe Ana s desde 2010-06-01
escena 1 "Antes"
  cuando 2005-01-01
  presentes Ana, Luis
  revela Ana s a Luis
escena 2 "Después"
  cuando 2011-01-01
  presentes Ana, Luis
  revela Ana s a Luis
"""
    n = Nucleo(lectura.leer(t))
    assert [c.regla.escenas for c in n.conflictos] == [("1",)]  # en 2005 aún no lo sabía


TIPADA = """historia "x"
tipo Color := negro | castaño | verde
propiedad ojos : Personaje → Color
estado herida : Personaje → Número
propiedad dueño : Objeto → Personaje
personaje Elena nace 1991 ojos castaño
personaje Luis
objeto barca
dueño barca Luis
escena 1 "Uno"
  cuando 2020-01-01
  presentes Elena
  herida Elena 2
escena 2 "Dos"
  cuando 2020-02-01
  presentes Elena
  herida Elena 0
"""


def test_tipos_y_propiedades_comprueban_sus_valores():
    n = Nucleo(lectura.leer(TIPADA))
    assert not n.conflictos
    assert n.rasgos("2") == {"Elena": {"ojos": "castaño", "herida": "2"}, "barca": {"dueño": "Luis"}}
    for mal, error in [
        ("ojos Elena verd", "¿querías decir verde"),
        ("ojos Luis 3", "no es Color"),
        ("herida Elena mucho", "un número"),
        ("dueño barca Faro", "personaje sin declarar"),
    ]:
        with pytest.raises(ErrorGhost, match=error):
            lectura.leer(TIPADA + "  " + mal + "\n")
    with pytest.raises(ErrorGhost, match="ya es una palabra del lenguaje"):
        lectura.leer('historia "x"\ntipo T := a | b\npropiedad edad : Personaje → T\n')


def test_una_propiedad_no_cambia_sin_motivo_y_un_estado_si():
    n = Nucleo(lectura.leer(TIPADA + "  ojos Elena verde\n"))
    assert [c.regla.motivo for c in n.conflictos] == [
        "Ojos de Elena: «castaño» en su ficha, pero «verde» en la escena 2"
    ]
    n = Nucleo(lectura.leer(TIPADA + '  cambia ojos Elena verde porque "lentillas"\n'))
    assert not n.conflictos and n.rasgos("2")["Elena"]["herida"] == "2"


MAGIA = """historia "x"
personaje Ana nace 2000-01-01
personaje Leo nace 1990-01-01
lugar Torre
objeto filtro en Torre
objeto amuleto en Torre
suceso olvida "olvida lo que pasó"
tipo Rango := noble | plebeyo
propiedad rango : Personaje → Rango
personaje Eco rango plebeyo
ley filtro : ∀ p, usa p filtro → olvida p antes de 1d "el filtro borra la memoria"
ley amuleto : ∀ p, tiene p amuleto → ¬ olvida p
ley corte : ∀ p, rango p = plebeyo ∧ presente p → ¬ tiene p amuleto
ley menores : ∀ p, edad p < 18 → ¬ usa p filtro
escena 1 "La torre"
  cuando 2020-06-01 10:00
  en Torre
  presentes Ana, Leo
  usa Leo filtro
"""


def leyes(texto):
    """Solo lo que dicen las leyes: el resto de avisos lo prueban otras pruebas."""
    n = Nucleo(lectura.leer(texto))
    return [t for t, _ in n.sin_explicar if "ley «" in t], [t for t, _ in n.abiertos if "ley «" in t], n


def choques_de_ley(texto):
    """[(motivo, [las líneas que chocan])]"""
    choques = Nucleo(lectura.leer(texto)).conflictos
    return [(c.regla.motivo, [h.texto for h in c.hechos]) for c in choques if c.regla.tipo == "ley"]


def test_ley_con_plazo_pendiente_cumplida_y_rota():
    rotas, abiertas, _ = leyes(MAGIA)
    assert not rotas and any("falta que pase «olvida Leo» antes de 1d" in x for x in abiertas)
    cumple = MAGIA + 'escena 2 "Después"\n  cuando 2020-06-01 20:00\n  presentes Leo\n  ocurre olvida Leo\n'
    rotas, abiertas, _ = leyes(cumple)
    assert not rotas and not any("ley" in x for x in abiertas)
    tarde = MAGIA + 'escena 2 "Días después"\n  cuando 2020-06-05\n  presentes Leo\n'
    rotas, _, _ = leyes(tarde)
    assert rotas == [
        "Por la ley «filtro» (el filtro borra la memoria): tras «usa Leo filtro» en la escena 1 tenía que "
        "pasar «olvida Leo» antes de 1d, y la escena 2 ya es después"
    ]


def test_ley_que_prohibe_invariante_y_edad():
    t = (
        MAGIA.replace("  usa Leo filtro\n", "  coge Leo amuleto\n  usa Ana filtro\n")
        + 'escena 2 "Luego"\n  cuando 2020-06-01 12:00\n  presentes Leo, Eco\n  ocurre olvida Leo\n  coge Eco filtro\n'
    )
    rotas = [motivo for motivo, _ in choques_de_ley(t)]
    assert any("ley «amuleto»" in x and "no puede ser «olvida Leo»" in x for x in rotas)  # lleva el amuleto
    assert not any("ley «menores»" in x for x in rotas)  # Ana tiene 20 años
    t2 = t.replace("personaje Ana nace 2000-01-01", "personaje Ana nace 2005-01-01")
    rotas2 = [motivo for motivo, _ in choques_de_ley(t2)]
    assert any("ley «menores»" in x and "«usa Ana filtro»" in x for x in rotas2)  # con 15 años
    t3 = t + "  coge Eco amuleto\n"
    rotas3 = [motivo for motivo, _ in choques_de_ley(t3)]
    assert any("ley «corte»" in x and "Eco" in x for x in rotas3)


AMULETO = """personaje Leo
personaje Ana
lugar Torre
objeto amuleto de Leo
objeto vela
suceso olvida "pierde la memoria"
ley amuleto : ∀ p, tiene p amuleto → ¬ olvida p
escena 1 "Uno"
  en Torre
  presentes Leo, Ana
  da Leo amuleto a Ana
  coge Leo vela
escena 2 "Dos"
  {orden}presentes Ana
  ocurre olvida Ana
"""


def test_ley_rota_cita_solo_las_lineas_que_chocan():
    """Z3 busca el grupo mínimo: la vela y quién está presente no pintan nada."""
    ((motivo, lineas),) = choques_de_ley(AMULETO.format(orden="tras 1\n  "))
    assert "en la escena 2 se cumple «tiene Ana amuleto»" in motivo
    assert lineas == [
        "ley amuleto : ∀ p tiene p amuleto → ¬ olvida p",
        "da Leo amuleto a Ana",
        "tras 1",
        "ocurre olvida Ana",
    ]


def test_ley_que_depende_del_orden_no_es_una_contradiccion():
    """Sin fechas ni «tras», la escena 2 podría pasar antes: se avisa, pero no se da por imposible."""
    texto = AMULETO.format(orden="")
    (rota,) = leyes(texto)[0]
    assert not choques_de_ley(texto) and rota.endswith("dilo con «tras» o con la fecha")


def test_una_ley_ayuda_a_saber_la_fecha():
    """Si en la torre solo se entra con veinte años, la escena tiene que ser del año en que Leo los tiene."""
    texto = """personaje Leo nace 2000-05-20
personaje Ana nace {nace}
lugar Torre
ley torre : ∀ p, en p Torre → edad p = 20
escena 1 "Uno"
  en Torre
  presentes Leo, Ana
"""
    n = Nucleo(lectura.leer(texto.format(nace="2000-09-01")))
    desde, hasta = (date.fromordinal(minuto // DIA) for minuto in n.extremos(n.inicio["1"]))
    assert not n.conflictos and date(2020, 8, 25) < desde < hasta < date(2021, 5, 25)
    ((motivo, lineas),) = choques_de_ley(texto.format(nace="1990-09-01"))  # con diez más no caben los dos
    assert "edad Ana = 20" in motivo
    assert {"personaje Leo nace 2000-05-20", "personaje Ana nace 1990-09-01"} <= set(lineas)


def test_ley_durante_vuelve_a_contar_cada_vez():
    texto = """personaje Leo
objeto vino
suceso baila "baila"
ley resaca : ∀ p, usa p vino → ¬ baila p durante 2d
escena 1 "Uno"
  cuando 2020-06-01
  usa Leo vino porque "fiesta"
escena 2 "Dos"
  cuando 2020-06-05
  usa Leo vino
escena 3 "Tres"
  cuando 2020-06-06
  ocurre baila Leo
"""
    ((motivo, _),) = choques_de_ley(texto)
    assert "desde «usa Leo vino» en la escena 2" in motivo and "pasa en la escena 3" in motivo


def test_ley_intencional():
    t = MAGIA + 'escena 2 "Días después"\n  cuando 2020-06-05\n  presentes Leo\n'
    t = t.replace("  usa Leo filtro\n", '  usa Leo filtro\n  intencional ley "el filtro era falso"\n')
    rotas, _, n = leyes(t)
    assert not rotas and n.intencionales and n.intencionales[0][2] == "el filtro era falso"


def test_ley_con_un_estado_vale_en_ese_momento():
    """Sin plazo, «→ sabe…» o «→ tiene…» no es algo que pueda pasar luego: tiene que ser verdad al ocurrir el suceso.
    Y como en los huecos, quien no consta que se enterara no lo sabe."""
    base = MAGIA.replace(
        '''ley filtro : ∀ p, usa p filtro → olvida p antes de 1d "el filtro borra la memoria"''',
        '''secreto receta "el filtro se hace con belladona"
ley receta : ∀ p, usa p filtro → sabe p receta "nadie usa el filtro sin saber qué lleva"''',
    )
    rotas, abiertas, _ = leyes(base)
    assert (
        any("en la escena 1 se cumple «usa Leo filtro», así que tendría que ser «sabe Leo receta»" in x for x in rotas)
        and not abiertas
    )
    sabe = base.replace("  usa Leo filtro\n", "  descubre Leo receta\n  usa Leo filtro\n")
    assert leyes(sabe)[0] == []
    tarde = base + 'escena 2 "Después"\n  cuando 2020-06-02\n  en Torre\n  presentes Leo\n  descubre Leo receta\n'
    assert any("sabe Leo receta" in x for x in leyes(tarde)[0])


def test_un_paquete_zip_no_es_una_historia(tmp_path, capsys):
    paquete = tmp_path / "NOVELA.ghost"
    with zipfile.ZipFile(paquete, "w") as z:
        z.writestr("manifest.json", "{}")
    assert principal.main(["revisar", str(paquete)]) == 2
    err = capsys.readouterr().err
    assert "paquete de GHOST Novel Engine" in err and "codec" not in err
