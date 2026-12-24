"""El validador de Lean: qué comprueba, qué no se atreve a decir y si coincide con el núcleo."""

from __future__ import annotations

import hashlib
import json
import os
import re

import al_azar
import pytest
from comun import RAIZ

from ghostwriter.contratos import contratos
from ghostwriter.formal import estado, lean
from ghostwriter.lenguaje import lectura
from ghostwriter.nucleo.nucleo import Nucleo

con_lean = pytest.mark.skipif(
    not lean.programa(), reason="el validador de Lean no está compilado (lake build en lean/)"
)

con_sh = pytest.mark.skipif(os.name == "nt", reason="el validador de mentira es un guion de sh")

PERSONAS = """personaje Ana nace 1990
personaje Eva nace 1995
personaje Leo
lugar Madrid
lugar París
viaje Madrid París 12h
secreto carta "la carta es falsa"
objeto llave de Leo
suceso fuego "arde la casa"
suceso ruina "se arruinan"
"""


def nucleo(texto):
    return Nucleo(lectura.leer(texto))


def historia(*escenas, fichas=""):
    """Cada escena, sus líneas separadas por «;»."""
    cuerpo = "".join(
        f'escena {n} "Escena {n}"\n' + "".join(f"  {linea.strip()}\n" for linea in escena.split(";") if linea.strip())
        for n, escena in enumerate(escenas, 1)
    )
    return PERSONAS + fichas + cuerpo


def reglas(dictamen, clase="hard"):
    return [falta["rule"] for falta in dictamen["violations"] if falta["kind"] == clase]


@con_lean
def test_la_mano_que_perdio_no_vuelve_sola():
    """El ejemplo del diseño: la pierde en el capítulo 3 y escribe con ella en el 8."""
    perdida = 'cambia Ana "mano izquierda" "perdida" porque "el accidente" | "Se la amputaron."'
    vuelve = 'presentes Ana; dato Ana "mano izquierda" "entera" | "Escribió con la mano izquierda."'
    texto = historia("presentes Ana; " + perdida, "tras 1; " + vuelve, fichas='dato Ana "mano izquierda" "entera"\n')
    dictamen = lean.validar(nucleo(texto))
    assert dictamen["status"] == "failed"
    (falta,) = [v for v in dictamen["violations"] if v["kind"] == "hard"]
    assert falta["rule"] == "state.unexplained_change"
    assert falta["entity"] == "Ana"
    assert falta["certified"]
    assert {fuente["scene"] for fuente in falta["sources"]} == {"1", "2"}
    # si se cuenta cómo la recupera, deja de ser una contradicción
    curada = texto.replace(
        'dato Ana "mano izquierda" "entera" |', 'cambia Ana "mano izquierda" "entera" porque "prótesis" |'
    )
    assert lean.validar(nucleo(curada))["status"] == "verified"


ROMPE = {
    "chronology.date": ("cuando 2024-05-02", "cuando 2024-05-01; tras 1"),
    "chronology.order": ("cuando 2024-05-02", "tras 1; cuando 2024-05-01"),
    "chronology.during": ("cuando 2024-05-01 10:00; dura 1h", "durante 1; cuando 2024-05-01 18:00"),
    "chronology.weekday": ("cuando 2024-05-01; dia lunes",),
    "age.in_scene": ("cuando 2024-05-01; presentes Ana; edad Ana 50",),
    "location.travel": (
        "cuando 2024-05-01 10:00; en Madrid; presentes Ana",
        "cuando 2024-05-01 12:00; en París; presentes Ana",
    ),
    "life.after_death": ("presentes Leo; muere Leo", "tras 1; presentes Leo"),
    "life.single_death": ("muere Leo", "tras 1; muere Leo"),
    "knowledge.first_time": ("presentes Ana; descubre Ana carta", "tras 1; presentes Ana; descubre Ana carta"),
    "identity.together": ("presentes Ana, Leo", "tras 1; mismo Ana Leo"),
}


@con_lean
@pytest.mark.parametrize("regla", ROMPE)
def test_cada_regla_dura_se_rompe_y_se_demuestra(regla):
    dictamen = lean.validar(nucleo(historia(*ROMPE[regla])))
    # de dos hechos que chocan se señala uno: la fecha o el orden
    esperadas = {"chronology.date", "chronology.order", "chronology.during"} if "chronology" in regla else {regla}
    assert dictamen["status"] == "failed"
    assert set(reglas(dictamen)) & {*esperadas, regla}
    assert all(falta["certified"] and falta["sources"] for falta in dictamen["violations"] if falta["kind"] == "hard")


@con_lean
def test_los_padres_nacen_antes_y_nadie_es_su_abuelo():
    joven = lean.validar(nucleo(historia("presentes Ana", fichas='relacion Ana "madre de" Eva\n')))
    assert reglas(joven) == ["kinship.generation"]
    vuelta = 'relacion Leo "padre de" Ana\nrelacion Ana "madre de" Leo\n'
    assert reglas(lean.validar(nucleo(historia("presentes Ana", fichas=vuelta)))) == ["kinship.generation"]


LEYES = """objeto filtro
propiedad rango : Personaje → Rango
estado altura : Personaje → Número
"""
ROMPE_LEY = {
    # ley, escenas, qué líneas se citan
    "¬ que vale siempre": (
        "∀ p, tiene p llave → ¬ en p Madrid",
        ("presentes Ana, Leo; da Leo llave a Ana", "tras 1; en Madrid; presentes Ana"),
        ["da Leo llave a Ana", "en Madrid", "presentes Ana"],
    ),
    "prohíbe un tiempo": (
        "∀ p, usa p filtro → ¬ fuego p durante 2d",
        (
            "cuando 2024-05-01 10:00; presentes Ana; usa Ana filtro",
            "cuando 2024-05-02 10:00; presentes Ana; ocurre fuego Ana",
        ),
        ["usa Ana filtro", "ocurre fuego Ana"],
    ),
    "edad": (
        "∀ p, edad p < 40 → ¬ usa p filtro",
        ("cuando 2024-05-01; presentes Ana; usa Ana filtro",),
        ["personaje Ana nace 1990", "usa Ana filtro"],
    ),
    "número": (
        "∀ p, altura p ≥ 1.75 → ¬ en p Madrid",
        ("en Madrid; presentes Ana; altura Ana 1.8",),
        ["altura Ana 1.8"],
    ),
    "propiedad": (
        "∀ p, rango p = plebeyo → ¬ en p Madrid",
        ("en Madrid; presentes Ana; rango Ana plebeyo",),
        ["rango Ana plebeyo"],
    ),
    "muerte": ("∀ p, muerto p → ¬ fuego", ("muere Leo", "tras 1; ocurre fuego"), ["muere Leo", "ocurre fuego"]),
}


def con_ley(ley, *escenas):
    return historia(*escenas, fichas=f'tipo Rango := noble | plebeyo\n{LEYES}ley mía : {ley} "así es este mundo"\n')


@con_lean
@pytest.mark.parametrize("caso", ROMPE_LEY)
def test_las_leyes_del_escritor_se_demuestran(caso):
    ley, escenas, citadas = ROMPE_LEY[caso]
    uno = nucleo(con_ley(ley, *escenas))
    dictamen = lean.validar(uno)
    (falta,) = [v for v in dictamen["violations"] if v["kind"] == "hard"]
    assert (falta["rule"], falta["certified"], dictamen["not_checked"]) == ("law.mía", True, [])
    assert falta["description"].startswith("Por la ley «mía» (así es este mundo): ")
    dichas = {fuente["text"] for fuente in falta["sources"]}
    assert {f'ley mía : {ley.replace(",", "")} "así es este mundo"', *citadas} <= dichas, dichas
    assert len(uno.conflictos) == 1  # el núcleo opina lo mismo


@con_lean
def test_una_ley_sobre_algo_que_nadie_cuenta_avisa_sin_acusar():
    dictamen = lean.validar(nucleo(con_ley("∀ p, usa p filtro → sabe p carta", "presentes Ana; usa Ana filtro")))
    assert (dictamen["status"], reglas(dictamen, "soft")) == ("warnings", ["law.mía"])


@con_lean
def test_una_ley_con_plazo_y_su_permiso():
    ley = "∀ p, usa p filtro → fuego p antes de 1d"
    escenas = ("cuando 2024-05-01; presentes Ana; usa Ana filtro", "cuando 2024-05-09; presentes Ana")
    (falta,) = lean.validar(nucleo(con_ley(ley, *escenas)))["violations"]
    assert falta["kind"] == "soft"
    assert "antes de 1d" in falta["description"]
    a_tiempo = (escenas[0], "cuando 2024-05-01 23:00; ocurre fuego Ana", escenas[1])
    adrede = (escenas[0] + '; intencional ley "el filtro era falso"', escenas[1])
    for bien in (a_tiempo, adrede, escenas[:1]):
        assert lean.validar(nucleo(con_ley(ley, *bien)))["status"] == "verified"


@con_lean
def test_el_orden_que_salva_una_ley_no_es_una_contradiccion():
    ley, escenas, _ = ROMPE_LEY["¬ que vale siempre"]
    suelto = [escena.replace("tras 1; ", "") for escena in escenas]
    assert lean.validar(nucleo(con_ley(ley, *suelto)))["status"] == "verified"


@con_lean
def test_el_dia_de_la_semana_se_demuestra_sin_fechas():
    juntas = lean.validar(nucleo(historia("dia lunes", "tras 1 al menos 1d como mucho 2d; dia sábado")))
    (falta,) = juntas["violations"]
    assert falta["certified"]


BLANDAS = {
    "knowledge.source": ("presentes Ana, Eva; revela Ana carta a Eva",),
    "perspective.present": ("presentes Ana; narra Eva",),
    "possession.holder": ("presentes Ana; usa Ana llave",),
    "body.wound": ('presentes Ana; sana Ana "fiebre"',),
    "events.causality": ("presentes Ana; ocurre ruina",),
}


@con_lean
@pytest.mark.parametrize("regla", BLANDAS)
def test_las_blandas_avisan_pero_no_suspenden(regla):
    dictamen = lean.validar(nucleo(historia(*BLANDAS[regla], fichas="regla fuego causa ruina\n")))
    assert dictamen["status"] == "warnings"
    assert reglas(dictamen, "soft") == [regla]


@con_lean
def test_una_duda_no_acusa_a_lo_que_se_sabe():
    texto = historia("presentes Leo; muere Leo #??", "tras 1; presentes Leo")
    dictamen = lean.validar(nucleo(texto))
    assert dictamen["status"] == "warnings"
    assert dictamen["violations"][0]["certainty"] == "UNCERTAIN"
    assert lean.validar(nucleo(texto.replace(" #??", " #?")))["violations"][0]["certainty"] == "INFERRED"


@con_lean
def test_lo_que_es_adrede_se_respeta_y_se_dice():
    dictamen = lean.validar(nucleo(historia("muere Leo", 'tras 1; presentes Leo; intencional vida "es un fantasma"')))
    assert dictamen["status"] == "verified"
    assert dictamen["not_checked"] == [{"what": "vida, en la escena 2", "why": "es adrede: es un fantasma"}]


@con_lean
def test_reescribir_dice_que_se_rompe_y_que_se_pierde():
    antes = nucleo(historia("presentes Leo; muere Leo", "presentes Ana; descubre Ana carta; tras 1"))
    despues = nucleo(historia("presentes Leo; muere Leo", "presentes Ana, Leo; tras 1"))
    dictamen = lean.validar(despues, antes=antes)
    assert dictamen["operation"] == "validate_rewrite"
    nuevas = {falta["rule"]: falta["introduced"] for falta in dictamen["violations"]}
    assert nuevas == {"life.after_death": True, "rewrite.facts_kept": True}
    igual = lean.validar(antes, antes=antes)
    assert igual["status"] == "verified"


@con_lean
@pytest.mark.parametrize("leyes", [0, 3])
def test_lean_y_el_nucleo_coinciden_en_historias_al_azar(leyes):
    """Dos programas distintos, el mismo resultado: si uno cambia de opinión, algo se ha roto."""
    rotas = 0
    for semilla in range(100):
        uno = nucleo(al_azar.historia(semilla, leyes))
        otro = lean.validar(uno)
        assert otro["status"] != "unchecked", otro["reason"]
        assert bool(reglas(otro)) == bool(uno.conflictos), f"semilla {semilla}"
        rotas += bool(uno.conflictos)
        assert all(falta["certified"] for falta in otro["violations"] if falta["kind"] == "hard"), f"semilla {semilla}"
    assert 40 < rotas < 90  # hay de las dos clases


@con_lean
@pytest.mark.parametrize("semilla, leyes", [(5665, 0), (5033, 3)])
def test_no_se_pierde_probando_semanas(semilla, leyes):
    """Escenas en domingo dentro de otras sin fecha: hay que ir a por el choque, no recorrer el calendario."""
    dictamen = lean.validar(nucleo(al_azar.historia(semilla, leyes)))
    assert all(falta["certified"] for falta in dictamen["violations"] if falta["kind"] == "hard")
    assert "hard" in {falta["kind"] for falta in dictamen["violations"]}


@con_lean
@pytest.mark.parametrize("libro", ["valdemora.ghost", "novela/triaca.ghost"])
def test_los_libros_de_ejemplo(libro):
    uno = nucleo((RAIZ / libro).read_text(encoding="utf-8"))
    assert bool(reglas(lean.validar(uno))) == bool(uno.conflictos)


def test_la_peticion_cumple_el_contrato_y_los_nombres_no_cambian():
    texto = historia("cuando 2024-05-01; en Madrid; presentes Ana, Leo; coge Ana llave", "tras 1; presentes Ana")
    uno = nucleo(texto)
    peticion = contratos.comprobar("estado-formal", estado.de_nucleo(uno, "c1"))
    ident = lambda p: {hecho["id"] for clase in p["facts"].values() for hecho in clase}
    # una línea más arriba mueve las demás, pero cada hecho sigue siendo el mismo
    movido = estado.de_nucleo(nucleo("# una nota\n" + texto))
    assert ident(movido) == ident(peticion)


LA_MANO = """tipo Mano := sana | perdida
propiedad mano_izquierda : Personaje → Mano
personaje Ana mano_izquierda sana
escena 3 "La sierra"
  cuando 2024-03-01 10:00
  presentes Ana
  cambia mano_izquierda Ana perdida porque "la sierra del taller"
escena 8 "La carta"
  cuando 2024-05-01 10:00
  presentes Ana
"""


@con_lean
def test_la_mano_que_se_pierde_y_vuelve():
    """Quien la pierde no puede tenerla luego sana, si la historia no cuenta por qué."""
    dictamen = lean.validar(nucleo(LA_MANO + "  mano_izquierda Ana sana\n"))
    (falta,) = dictamen["violations"]
    assert (dictamen["status"], falta["entity"], falta["certified"]) == ("failed", "Ana", True)
    assert set(falta["scenes"]) == {"3", "8"}
    explicada = lean.validar(nucleo(LA_MANO + '  cambia mano_izquierda Ana sana porque "una prótesis"\n'))
    assert explicada["status"] == "verified"


def test_sin_lean_se_dice_y_no_parece_un_aprobado(monkeypatch):
    monkeypatch.setattr(lean, "programa", lambda: None)
    dictamen = lean.validar(nucleo(historia("presentes Ana")))
    assert (dictamen["status"], dictamen["checked"]) == ("unchecked", [])
    assert dictamen["reason"] == lean.SIN_LEAN


@con_sh
def test_si_lean_falla_se_dice(monkeypatch, tmp_path):
    roto = tmp_path / "roto"
    roto.write_text("#!/bin/sh\necho mal >&2\nexit 3\n")
    roto.chmod(0o755)
    monkeypatch.setattr(lean, "programa", lambda: roto)
    dictamen = lean.validar(nucleo(historia("presentes Ana")))
    assert dictamen["status"] == "unchecked"
    assert "mal" in dictamen["reason"]


@con_sh
def test_un_validador_antiguo_no_se_da_por_bueno(monkeypatch, tmp_path):
    """Uno compilado antes de que hubiera leyes las pasaría por alto sin decir nada."""
    monkeypatch.setattr(lean, "programa", lambda: None)
    dictamen = {**lean.pedir(estado.de_nucleo(nucleo(historia("presentes Ana")))), "version": "1.0"}
    viejo = tmp_path / "viejo"
    viejo.write_text(f"#!/bin/sh\ncat <<'FIN'\n{json.dumps(dictamen)}\nFIN\n")
    viejo.chmod(0o755)
    monkeypatch.setattr(lean, "programa", lambda: viejo)
    assert lean.validar(nucleo(historia("presentes Ana")))["reason"] == lean.ANTIGUO


def test_el_validador_que_viene_compilado_sale_de_este_codigo():
    carpeta = RAIZ / "lean"
    sueltos = [carpeta / nombre for nombre in ("Ghostwriter.lean", "Main.lean", "lakefile.toml", "lean-toolchain")]
    codigo = b"".join(archivo.read_bytes() for archivo in [*sorted(carpeta.glob("Ghostwriter/*.lean")), *sueltos])
    firmas = list(carpeta.glob("bin/*/fuentes.sha256"))
    assert firmas
    atrasados = [f.parent.name for f in firmas if f.read_text().strip() != hashlib.sha256(codigo).hexdigest()]
    assert not atrasados, "ha cambiado el código de Lean: mira «Tocar el validador de Lean» en MANTENER.md"


def test_en_lean_no_hay_nada_dado_por_bueno():
    """Un «sorry» o un axioma nuevo dejarían las demostraciones en papel mojado."""
    for archivo in (RAIZ / "lean").glob("**/*.lean"):
        if ".lake" not in archivo.parts:
            codigo = re.sub(r"/-.*?-/|--.*", "", archivo.read_text(encoding="utf-8"), flags=re.S)
            assert not re.search(r"\b(sorry|axiom|native_decide|admit)\b", codigo), archivo.name
