"""Sagas: varias historias como libros de una obra, comprobadas juntas."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from comun import RAIZ

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.grafo.elementos import ErrorGrafo
from ghostwriter.ia.asistente import menciones
from ghostwriter.ia.asistente.asistente import Asistente
from ghostwriter.ia.asistente.pistas import Pistas
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost, Escena
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.saga import comprobacion, edicion, formato, quien, referencias, union
from ghostwriter.saga.comprobacion import SEPARALOS
from ghostwriter.taller.taller import Taller

UNO = """historia "Uno"
personaje Ana nace 1950
personaje Beto nace 1952
lugar Casa
secreto s "algo"
objeto llave de Ana
vinculo Ana Beto afecto 1 confianza 1
escena 1 "boda"
  cuando 1980
  en Casa
  presentes Ana, Beto
  descubre Beto s
escena 2 "pelea"
  cuando 1981
  presentes Ana, Beto
  da Ana llave a Beto
  vinculo Ana Beto afecto -2 confianza -1 porque "se pelean por la herencia"
escena 3 "entierro"
  cuando 1982
  presentes Beto
  muere Ana
"""
# Un libro posterior que da por sabido lo del primero, bien.
DOS_BIEN = """historia "Dos"
personaje Ana nace 1950
personaje Beto nace 1952
personaje Carla nace 1980
lugar Casa
secreto s "algo"
sabe Beto s
objeto llave de Beto
vinculo Ana Beto afecto -2 confianza -1
escena 1 "visita"
  cuando 1990
  en Casa
  presentes Beto, Carla
"""


def unida(textos, extra=""):
    s = formato.leer('saga "Prueba"\n' + "".join(f'libro "{r}"\n' for r in textos) + extra)
    u = union.unir(s, textos)
    n = Nucleo(union.leer_unida(u))
    solos = {b.numero: comprobacion.lo_que_ve(Nucleo(lectura.leer(textos[b.ruta]))) for b in u.libros}
    return u, n, comprobacion.comprobar(u, n, solos)


def motivos(avisos):
    return [referencias.legible(a.motivo, {1: "Uno", 2: "Dos"}) for a in avisos]


def test_leer_una_saga():
    s = formato.leer(
        'saga "Crónicas"\nlibro "a.ghost"\nlibro "b.ghost" mundo Sueño\ndistinto Ana en 2\n'
        "mismo Ana Anita\n# comentario\n"
    )
    assert s.titulo == "Crónicas" and [(b.numero, b.ruta, b.mundo) for b in s.libros] == [
        (1, "a.ghost", "principal"),
        (2, "b.ghost", "Sueño"),
    ]
    assert s.mundos() == ["principal", "Sueño"] and s.distintos == {2: {"Ana"}} and s.mismos == {"Anita": "Ana"}


@pytest.mark.parametrize(
    "texto, error",
    [
        ('libro "a.ghost"', "empieza por"),
        ('saga "x"\nlibro "a.txt"', "historia .ghost"),
        ('saga "x"\nlibro "a.ghost"\nlibro "a.ghost"', "ya es un libro"),
        ('saga "x"\nlibro "a.ghost"\ndistinto Ana en 4', "no hay libro 4"),
        ('saga "x"\nlibro "a.ghost"\nmismo Ana Ana', "mismo NOMBRE"),
        ('saga "x"', "no tiene libros"),
        ('saga "x"\nlibro "a.ghost"\nlibros "b.ghost"', "no entiendo"),
    ],
)
def test_errores_al_leer(texto, error):
    with pytest.raises(ErrorGhost, match=error):
        formato.leer(texto)


def test_escribir_una_saga_nueva():
    t = formato.escribir('Las "crónicas"', ["a.ghost", "b.ghost"])
    assert formato.leer(t).titulo == "Las 'crónicas'"
    for titulo, libros, error in [
        ("", ["a.ghost", "b.ghost"], "título"),
        ("x", ["a.ghost"], "al menos dos"),
        ("x", ["a.ghost", "a.ghost"], "una vez"),
    ]:
        with pytest.raises(ErrorGhost, match=error):
            formato.escribir(titulo, libros)


def test_escenas_legibles():
    t = {1: "Uno", 2: "Dos"}
    assert (
        referencias.legible("Ana está en la escena L2-3, pero ya ha muerto en la L1-8", t)
        == "Ana está en la escena 3 de «Dos», pero ya ha muerto en la 8 de «Uno»"
    )
    assert referencias.legible("en la L2-3 y la L1-8", t, propio=2) == "en la 3 y la 8 de «Uno»"
    assert referencias.de_escena("L12-4b") == (12, "4b") and referencias.de_escena("4") is None


def test_lo_que_dos_libros_declaran_igual_cuenta_una_vez():
    u, n, avisos = unida({"uno.ghost": UNO, "dos.ghost": DOS_BIEN})
    assert u.texto.count("personaje Beto") == 1 and u.texto.count("lugar Casa") == 1
    assert list(n.libro.escenas) == ["L1-1", "L1-2", "L1-3", "L2-1"] and u.titulos == {1: "Uno", 2: "Dos"}
    assert avisos == []


def test_cada_linea_unida_vuelve_a_su_libro():
    u, n, _ = unida({"uno.ghost": UNO, "dos.ghost": DOS_BIEN})
    lineas = u.texto.splitlines()
    for linea, (libro, original) in u.mapa.items():
        texto = (UNO if libro == 1 else DOS_BIEN).splitlines()[original - 1]
        assert texto.split()[0] == lineas[linea - 1].split()[0]
    assert u.libro_de("L2-1") == 2


def test_un_libro_posterior_que_dice_mas_mejora_la_declaracion():
    u, _, avisos = unida(
        {"uno.ghost": UNO, "dos.ghost": DOS_BIEN.replace("personaje Beto nace 1952", "personaje Beto")}
    )
    assert "personaje Beto nace 1952" in u.texto and avisos == []


def test_dos_libros_que_declaran_distinto():
    dos = DOS_BIEN.replace("personaje Beto nace 1952", "personaje Beto nace 1960")
    _, _, avisos = unida({"uno.ghost": UNO, "dos.ghost": dos})
    assert [a.clase for a in avisos] == ["distinto"] and "Beto" in avisos[0].motivo
    assert {s[0] for s in avisos[0].sitios} == {1, 2}


def test_un_muerto_que_vuelve_en_otro_libro():
    dos = DOS_BIEN.replace("presentes Beto, Carla", "presentes Ana, Beto, Carla")
    _, _, avisos = unida({"uno.ghost": UNO, "dos.ghost": dos})
    m = motivos(avisos)
    assert any("Ana" in x and "1 de «Dos»" in x and "3 de «Uno»" in x for x in m), m
    a = next(a for a in avisos if a.clase == "choque")
    assert {(lb, esc) for lb, _, esc in a.sitios} >= {(1, "3"), (2, "1")}


def test_un_libro_solo_no_ve_lo_que_ve_la_saga():
    dos = DOS_BIEN.replace("presentes Beto, Carla", "presentes Ana, Beto, Carla")
    assert not Nucleo(lectura.leer(dos)).conflictos
    _, n, avisos = unida({"uno.ghost": UNO, "dos.ghost": dos})
    assert n.conflictos and avisos


@pytest.mark.parametrize(
    "cambio, falla",
    [
        (None, None),
        (("sabe Beto s", "sabe Carla s"), "Carla no sabe «algo»"),
        (("objeto llave de Beto", "objeto llave de Carla"), "llave"),
        (("vinculo Ana Beto afecto -2 confianza -1", "vinculo Ana Beto afecto 3 confianza 3"), "Ana"),
    ],
)
def test_lo_que_se_da_por_sabido_se_comprueba(cambio, falla):
    dos = DOS_BIEN if not cambio else DOS_BIEN.replace(*cambio)
    uno = UNO.replace("lugar Casa\n", "personaje Carla nace 1980\nlugar Casa\n", 1)  # Carla ya estaba en el primero
    u, _, avisos = unida({"uno.ghost": uno, "dos.ghost": dos})
    estado = [a for a in avisos if a.clase == "estado"]
    if falla is None:
        assert estado == [] and u.esperados
    else:
        assert len(estado) == 1 and falla in estado[0].motivo and estado[0].motivo.startswith("Al empezar el libro 2")
        assert estado[0].sitios[0][0] == 2


def test_lo_que_solo_existe_en_un_libro_no_se_espera():
    dos = DOS_BIEN.replace("sabe Beto s", 'sabe Beto s\nsecreto t "otra cosa"\nsabe Carla t')
    u, n, avisos = unida({"uno.ghost": UNO, "dos.ghost": dos})
    assert not any(e[2] == "sabe" and e[3][0] == "Carla" for e in u.esperados) and avisos == []


def test_distinto_hace_otra_persona_con_el_mismo_nombre():
    dos = (
        DOS_BIEN.replace("presentes Beto, Carla", "presentes Ana, Beto, Carla")
        .replace("personaje Ana nace 1950", "personaje Ana nace 1985")
        .replace("vinculo Ana Beto afecto -2 confianza -1\n", "")
    )
    _, _, avisos = unida({"uno.ghost": UNO, "dos.ghost": dos}, "distinto Ana en 2\n")
    assert not [a for a in avisos if a.clase in ("choque", "distinto")]


def test_mismo_junta_dos_nombres():
    dos = (
        DOS_BIEN.replace("presentes Beto, Carla", "presentes Anita, Beto, Carla")
        .replace("personaje Ana nace 1950", "personaje Anita nace 1950")
        .replace("vinculo Ana Beto", "vinculo Anita Beto")
    )
    _, _, avisos = unida({"uno.ghost": UNO, "dos.ghost": dos}, "mismo Ana Anita\n")
    assert any(a.clase == "choque" and "Ana" in a.motivo for a in avisos)


def test_otro_mundo_no_se_compara():
    dos = DOS_BIEN.replace("presentes Beto, Carla", "presentes Ana, Beto, Carla")
    s = formato.leer('saga "x"\nlibro "uno.ghost"\nlibro "dos.ghost" mundo Sueño\n')
    textos = {"uno.ghost": UNO, "dos.ghost": dos}
    for mundo, escenas in [("principal", ["L1-1", "L1-2", "L1-3"]), ("Sueño", ["L2-1"])]:
        u = union.unir(s, textos, mundo)
        n = Nucleo(union.leer_unida(u))
        solos = {b.numero: comprobacion.lo_que_ve(Nucleo(lectura.leer(textos[b.ruta]))) for b in u.libros}
        assert list(n.libro.escenas) == escenas and comprobacion.comprobar(u, n, solos) == []
    with pytest.raises(ErrorGhost, match="no tiene el mundo"):
        union.unir(s, textos, "Otro")


def test_un_error_de_un_libro_dice_su_libro_y_su_linea():
    s = formato.leer('saga "x"\nlibro "uno.ghost"\nlibro "dos.ghost"\n')
    with pytest.raises(ErrorGhost, match=r"dos\.ghost \(libro 2\), línea 5"):
        union.leer_unida(union.unir(s, {"uno.ghost": UNO, "dos.ghost": DOS_BIEN.replace("lugar Casa", "lugar")}))


@pytest.fixture(scope="module")
def taller():
    return Taller(RAIZ)


def test_el_ejemplo_tiene_los_tres_fallos_entre_libros(taller):
    h = taller.historias.ver("cronicas.saga")
    assert h["titulo"] == "Crónicas de Valdemora" and [b["archivo"] for b in h["saga"]["libros"]] == [
        "valdemora.ghost",
        "maquinaria.ghost",
    ]
    m = [a["motivo"] for a in h["avisos"]]
    assert len(m) == 3
    assert (
        "Julia está en la escena 3 de «La maquinaria de Valdemora», pero ya ha muerto en la 8 de «Las horas de Valdemora»"
        in m
    )
    assert any(x.startswith("Tomás da «llave» en la escena 5") for x in m)
    assert any(x.startswith("Al empezar el libro 2") and "llave" in x for x in m)


def test_cada_libro_solo_no_tiene_avisos_propios_pero_si_los_de_su_saga(taller):
    b = taller.historias.ver("maquinaria.ghost")
    assert not [a for a in b["avisos"] if a["clase"] == "choque"]
    sg = [a for a in b["avisos"] if a["clase"] == "saga"]
    assert len(sg) == 3 and all(a["saga"] == "cronicas.saga" and a["libro"] == 2 for a in sg)
    julia = next(a for a in sg if a["motivo"].startswith("Julia"))
    assert (
        julia["escena"] == "3"
        and {f["linea"] for f in julia["hechos"]}
        and julia["motivo"] == "Julia está en la escena 3, pero ya ha muerto en la 8 de «Las horas de Valdemora»"
    )
    uno = [a for a in taller.historias.ver("valdemora.ghost")["avisos"] if a["clase"] == "saga"]
    assert len(uno) == 1 and uno[0]["escena"] == "8"


def test_el_grafo_de_la_saga(taller):
    d = taller.grafos.ver({"archivo": "cronicas.saga"})
    assert d["bloques"][0]["h"] == "Entre libros · 3 avisos"
    editar = [
        t["editar"] for linea in d["bloques"][0]["lineas"] for t in linea if isinstance(t, dict) and "editar" in t
    ]
    assert ["3", 91, "maquinaria.ghost"] in editar or any(e[0] == "3" and e[2] == "maquinaria.ghost" for e in editar)
    assert {n["id"] for n in d["grafo"]["nodos"]} == {"libro:1", "libro:2"}
    libro = taller.grafos.ver({"archivo": "cronicas.saga", "vista": "ficha", "args": "libro:2"})
    assert (
        libro["abrir"] == {"archivo": "maquinaria.ghost", "escena": None}
        or libro["abrir"]["archivo"] == "maquinaria.ghost"
    )
    clara = taller.grafos.ver({"archivo": "cronicas.saga", "vista": "ficha", "args": "personaje:Clara"})
    assert "2 libros" in clara["subtitulo"] or any("libro" in b["h"].lower() for b in clara["bloques"])
    esc = taller.grafos.ver({"archivo": "cronicas.saga", "vista": "escena", "args": "L2-3"})
    assert esc["abrir"] == {"archivo": "maquinaria.ghost", "escena": "3"} and esc["saga"]
    imp = taller.grafos.ver({"archivo": "cronicas.saga", "vista": "impacto", "args": "escena:L1-8"})
    assert "L2-3" in str(imp["bloques"])


def test_una_saga_no_tiene_versiones_ni_se_escribe(taller):
    with pytest.raises(ErrorGrafo, match="por libro"):
        taller.grafos.ver({"archivo": "cronicas.saga", "vista": "revisar"})
    with pytest.raises(ErrorGhost, match="es una saga"):
        taller.versionado.lista("cronicas.saga")


def test_crear_una_saga(tmp_path):
    for f in ("valdemora.ghost", "valdemora.md", "maquinaria.ghost", "maquinaria.md"):
        shutil.copy(RAIZ / f, tmp_path / f)
    t = Taller(tmp_path)
    h = t.pantalla_saga.crear({"titulo": "Mis crónicas", "libros": ["valdemora.ghost", "maquinaria.ghost"]})
    assert h["archivo"] == "mis-cronicas.saga" or h["archivo"].endswith(".saga")
    assert (tmp_path / h["archivo"]).read_text(encoding="utf-8").startswith('saga "Mis crónicas"')
    assert t.archivos()["sagas"] == [h["archivo"]] and len(h["avisos"]) == 3
    with pytest.raises(ErrorGhost, match="ya existe"):
        t.pantalla_saga.crear({"titulo": "Mis crónicas", "libros": ["valdemora.ghost", "maquinaria.ghost"]})
    with pytest.raises(ErrorGhost):
        t.pantalla_saga.crear({"titulo": "Otra", "libros": ["valdemora.ghost", "no-existe.ghost"]})


def test_una_saga_con_un_libro_que_falta(tmp_path):
    shutil.copy(RAIZ / "valdemora.ghost", tmp_path)
    shutil.copy(RAIZ / "valdemora.md", tmp_path)
    (tmp_path / "rota.saga").write_text('saga "Rota"\nlibro "valdemora.ghost"\nlibro "falta.ghost"\n', "utf-8")
    t = Taller(tmp_path)
    assert "falta.ghost" in t.historias.ver("rota.saga")["saga"]["error"]
    with pytest.raises(ErrorGhost, match="falta.ghost"):
        t.grafos.ver({"archivo": "rota.saga"})
    avisos = [a for a in t.historias.ver("valdemora.ghost")["avisos"] if a["clase"] == "saga"]
    assert len(avisos) == 1 and "No se puede comprobar la saga rota.saga" in avisos[0]["motivo"]


def test_la_saga_se_lee_como_la_lee_el_escritor(taller):
    """Los nombres internos (L2-3, «L2 · …») no se ven; los enlaces siguen apuntando a lo mismo."""
    esc = taller.grafos.ver({"archivo": "cronicas.saga", "vista": "escena", "args": "L2-3"})
    assert esc["titulo"] == "3. El taller" and esc["subtitulo"].startswith("Escena 3 del libro 2, «La maquinaria")
    avisos = next(b for b in esc["bloques"] if b["h"].startswith("Avisos"))
    assert "".join(t if isinstance(t, str) else t["t"] for t in avisos["lineas"][0]).startswith(
        "Julia está en la escena 3, pero ya ha muerto en la 8 de «Las horas de Valdemora»"
    )
    cap = taller.grafos.ver({"archivo": "cronicas.saga", "vista": "capitulo", "args": "L2 · I. La llamada"})
    assert cap["titulo"] == "I. La llamada"
    ir = [t for linea in cap["bloques"][0]["lineas"] for t in linea if isinstance(t, dict) and "ir" in t]
    assert ir[0]["t"].startswith("1. El estudio") and ir[0]["ir"] == "escena:L2-1"
    todo = str(taller.grafos.ver({"archivo": "cronicas.saga"})["bloques"][0])
    assert "'t': 'escena L2" not in todo and "ir a la escena 3 de «La maquinaria de Valdemora»" in todo


def test_en_la_app_cada_mundo_tiene_sus_avisos_y_su_titulo(tmp_path):
    muere = 'historia "{}"\npersonaje Eva\nlugar Casa\nescena 1 "a"\n  cuando 1990\n  presentes Eva\n{}'
    (tmp_path / "a.ghost").write_text(muere.format("Real", ""), encoding="utf-8")
    (tmp_path / "b.ghost").write_text(muere.format("Sueño uno", "  muere Eva\n"), encoding="utf-8")
    (tmp_path / "c.ghost").write_text(muere.format("Sueño dos", "").replace("1990", "1995"), encoding="utf-8")
    (tmp_path / "x.saga").write_text(
        'saga "X"\nlibro "a.ghost"\nlibro "b.ghost" mundo Sueño\nlibro "c.ghost" mundo Sueño\n', encoding="utf-8"
    )
    t = Taller(tmp_path)
    h = t.historias.ver("x.saga")
    assert [b["titulo"] for b in h["saga"]["libros"]] == ["Real", "Sueño uno", "Sueño dos"]
    assert len(h["avisos"]) == 1 and "«Sueño dos»" in h["avisos"][0]["motivo"]  # en el otro mundo, y con su título
    assert t.grafos.buscar({"archivo": "x.saga", "q": "Sueño dos", "mundo": "Sueño"})


TRES = """# Mis crónicas
saga "Crónicas"   # el título puede cambiar

libro "a.ghost"
# el segundo es el más largo
libro "b.ghost"  # borrador
libro "c.ghost" mundo Sueño

distinto Ana en 2
distinto "La torre" en 3
mismo Clara Odette
"""


def cambia(accion, texto=TRES, **d):
    return edicion.cambiar(texto, accion, **d)


def test_ordenar_los_libros_conserva_comentarios_y_quien_es_otro():
    t = cambia("orden", orden=[3, 1, 2])
    s = formato.leer(t)
    assert [(b.ruta, b.mundo) for b in s.libros] == [
        ("c.ghost", "Sueño"),
        ("a.ghost", "principal"),
        ("b.ghost", "principal"),
    ]
    assert s.distintos == {3: {"Ana"}, 1: {"La torre"}}  # siguen siendo los de los mismos libros
    assert "# Mis crónicas" in t and "# el segundo es el más largo" in t and 'libro "b.ghost"  # borrador' in t
    assert cambia("orden", orden=[1, 2, 3]) == TRES
    for mal in ([1, 2], [1, 1, 2], [1, 2, 4]):
        with pytest.raises(ErrorGhost, match="cada libro"):
            cambia("orden", orden=mal)


def test_anadir_y_quitar_libros():
    s = formato.leer(cambia("anadir", ruta="d.ghost"))
    assert (s.libros[-1].ruta, s.libros[-1].numero) == ("d.ghost", 4)
    with pytest.raises(ErrorGhost, match="ya es un libro"):
        cambia("anadir", ruta="a.ghost")
    s = formato.leer(cambia("quitar", numero=2))
    assert [b.ruta for b in s.libros] == ["a.ghost", "c.ghost"] and s.distintos == {2: {"La torre"}}
    with pytest.raises(ErrorGhost, match="único libro"):
        edicion.cambiar('saga "x"\nlibro "a.ghost"\n', "quitar", numero=1)
    with pytest.raises(ErrorGhost, match="no hay libro 7"):
        cambia("quitar", numero=7)


def test_titulo_y_mundo():
    t = cambia("titulo", titulo='  Las "otras"  crónicas ')
    assert formato.leer(t).titulo == "Las 'otras' crónicas" and "# el título puede cambiar" in t
    s = formato.leer(cambia("mundo", numero=2, mundo="Mundo del sueño"))
    assert s.libros[1].mundo == "Mundo del sueño"
    assert formato.leer(cambia("mundo", numero=3, mundo="")).mundos() == ["principal"]
    with pytest.raises(ErrorGhost, match="título"):
        cambia("titulo", titulo="  ")


def test_unir_y_separar_nombres():
    s = formato.leer(cambia("mismo", nombre="Tomás", otro="Tomás Ibarra"))
    assert s.mismos == {"Odette": "Clara", "Tomás Ibarra": "Tomás"}
    s = formato.leer(cambia("mismo", nombre="Ana", otro="Clara"))  # Odette ya era Clara: ahora las dos son Ana
    assert s.nombre("Odette") == s.nombre("Clara") == "Ana"
    s = formato.leer(cambia("mismo", nombre="Odette", otro="Lucía"))
    assert s.nombre("Lucía") == "Clara"
    with pytest.raises(ErrorGhost, match="ya cuentan"):
        cambia("mismo", nombre="Odette", otro="Clara")
    assert formato.leer(cambia("separar", nombre="Odette")).mismos == {}
    assert formato.leer(cambia("distinto", nombre="Clara Ibarra", numero=2)).distintos[2] == {"Ana", "Clara Ibarra"}
    with pytest.raises(ErrorGhost, match="ya es otro"):
        cambia("distinto", nombre="Ana", numero=2)
    assert 2 not in formato.leer(cambia("igual", nombre="Ana", numero=2)).distintos
    for accion, d in (("separar", {"nombre": "Ana"}), ("igual", {"nombre": "Ana", "numero": 1}), ("volar", {})):
        with pytest.raises(ErrorGhost):
            cambia(accion, **d)


def test_dos_nombres_no_se_unen_en_circulo():
    with pytest.raises(ErrorGhost, match="ya es otro nombre"):
        formato.leer('saga "x"\nlibro "a.ghost"\nmismo Ana Clara\nmismo Clara Ana\n')


def test_se_unen_nombres_de_varias_palabras():
    dos = (
        DOS_BIEN.replace("presentes Beto, Carla", 'presentes "Ana Ruiz", Beto, Carla')
        .replace("personaje Ana nace 1950", 'personaje "Ana Ruiz"')
        .replace("vinculo Ana Beto", 'vinculo "Ana Ruiz" Beto')
        .replace('1 "visita"', '1 "Ana Ruiz"')
    )
    for extra, nombre in (('mismo Ana "Ana Ruiz"\n', "Ana"), ('mismo "Ana Ruiz" Ana\n', "Ana Ruiz")):
        u, _, avisos = unida({"uno.ghost": UNO, "dos.ghost": dos}, extra)
        assert any(a.motivo.startswith(f"{nombre} está en la escena L2-1, pero ya ha muerto") for a in avisos)
        assert 'escena L2-1 "Ana Ruiz"' in u.texto  # un título no se toca


def test_quien_es_otro_se_lee_bien_en_los_avisos():
    assert referencias.legible("Clara·L2 usa «llave»", {1: "Uno", 2: "Dos"}) == "Clara (del libro 2) usa «llave»"
    assert referencias.legible("Clara·L2 usa «llave»", {1: "Uno", 2: "Dos"}, propio=2) == "Clara usa «llave»"


def filas(texto, **libros):
    s = formato.leer(texto)
    hs = {b.numero: lectura.leer(libros[Path(b.ruta).stem]) for b in s.libros}
    return {f["id"]: f for f in quien.quien_es_quien(s, hs)["personaje"]}


def test_quien_es_quien():
    a = 'personaje Clara\npersonaje Tomás\npersonaje Vidal\npersonaje Forastero\nescena 1 "x"\nmismo Vidal Forastero\n'
    b = 'personaje "Clara Ibarra"\npersonaje Tomas\npersonaje Vidal\npersonaje Odette\n'
    f = filas('saga "x"\nlibro "a.ghost"\nlibro "b.ghost"\n', a=a, b=b)
    assert f["Vidal"]["libros"] == {1: ["Vidal"], 2: ["Vidal"]} and f["Clara"]["libros"] == {1: ["Clara"]}
    assert f["Clara"]["parecido"] == "Clara Ibarra" and f["Tomas"]["parecido"] == "Tomás"
    assert f["Vidal"]["parecido"] is None and f["Odette"]["parecido"] is None
    assert f["Forastero"]["tambien"] == [[1, "Vidal"]]
    f = filas('saga "x"\nlibro "a.ghost"\nlibro "b.ghost"\nmismo Clara Odette\ndistinto Vidal en 2\n', a=a, b=b)
    assert f["Clara"]["libros"] == {1: ["Clara"], 2: ["Odette"]} and "Odette" not in f
    assert f["Vidal"]["libros"] == {1: ["Vidal"]} and f["Vidal·L2"]["libros"] == {2: ["Vidal"]}
    assert f["Vidal·L2"]["nombre"] == "Vidal" and f["Vidal·L2"]["distinto"] == 2


@pytest.fixture
def copia(tmp_path):
    for f in ("valdemora.ghost", "valdemora.md", "maquinaria.ghost", "maquinaria.md", "cronicas.saga"):
        shutil.copy(RAIZ / f, tmp_path / f)
    (tmp_path / "otra.ghost").write_text('historia "Otra"\npersonaje Clara\nescena 1 "a"\n  presentes Clara\n', "utf-8")
    return Taller(tmp_path)


def cambiar(t, accion, **d):
    return t.pantalla_saga.cambiar({"archivo": "cronicas.saga", "accion": accion, **d})


def test_la_pantalla_cambia_la_saga_y_se_deshace(copia):
    ruta = copia.carpeta.raiz / "cronicas.saga"
    antes = ruta.read_text(encoding="utf-8")
    h = cambiar(copia, "distinto", nombre="Julia", numero=2)
    motivos = [a["motivo"] for a in h["avisos"]]
    assert h["deshacer"] and not any("muerto" in m for m in motivos)  # la Julia que murió es otra
    assert any(m.startswith("Julia (del libro 2) aparece") for m in motivos)  # y a esta nadie la presenta
    assert "Julia (del libro 2)" in [
        x["nombre"] for x in copia.grafos.buscar({"archivo": "cronicas.saga", "q": "julia"})
    ]
    assert Asistente(copia, "cronicas.saga").novela.nombre("personaje:Julia·L2") == "Julia (del libro 2)"
    h = cambiar(copia, "anadir", libro="otra.ghost")
    assert [(b["archivo"], b["titulo"], b["escenas"]) for b in h["saga"]["libros"]][2] == ("otra.ghost", "Otra", 1)
    h = cambiar(copia, "orden", orden=[3, 1, 2])
    assert [b["archivo"] for b in h["saga"]["libros"]] == ["otra.ghost", "valdemora.ghost", "maquinaria.ghost"]
    assert next(f for f in h["saga"]["quien"]["principal"]["personaje"] if f["id"] == "Julia·L3")["distinto"] == 3
    json.dumps(h)
    for _ in range(3):
        h = cambiar(copia, "deshacer")
    assert ruta.read_text(encoding="utf-8") == antes and not h["deshacer"] and len(h["avisos"]) == 3
    assert not list(copia.carpeta.raiz.glob(".ghostwriter/**/HEAD"))  # una saga no guarda versiones: van por libro
    with pytest.raises(ErrorGhost, match="no encuentro"):
        cambiar(copia, "anadir", libro="../fuera.ghost")


def test_un_cambio_que_rompe_la_saga_no_se_guarda(copia):
    ruta = copia.carpeta.raiz / "cronicas.saga"
    antes = ruta.read_text(encoding="utf-8")
    (copia.carpeta.raiz / "otra.ghost").write_text("personaje\n", "utf-8")
    with pytest.raises(ErrorGhost, match="No lo he cambiado"):
        cambiar(copia, "anadir", libro="otra.ghost")
    assert ruta.read_text(encoding="utf-8") == antes


def test_una_saga_rota_se_abre_y_se_arregla_quitando_el_libro(copia):
    (copia.carpeta.raiz / "maquinaria.ghost").unlink()
    h = copia.historias.ver("cronicas.saga")
    assert "maquinaria.ghost" in h["saga"]["error"] and h["saga"]["libros"][1]["falta"]
    assert h["saga"]["libros"][0]["escenas"] == 24 and h["avisos"] == []
    cambiar(copia, "anadir", libro="otra.ghost")  # sigue rota, pero se puede ir arreglando
    h = cambiar(copia, "quitar", numero=2)
    assert h["saga"]["error"] is None and [b["archivo"] for b in h["saga"]["libros"]] == [
        "valdemora.ghost",
        "otra.ghost",
    ]


def test_una_saga_en_una_subcarpeta_con_libros_de_fuera(copia):
    (copia.carpeta.raiz / "sagas").mkdir()
    (copia.carpeta.raiz / "sagas" / "s.saga").write_text('saga "S"\nlibro "../valdemora.ghost"\n', "utf-8")
    h = copia.pantalla_saga.cambiar({"archivo": "sagas/s.saga", "accion": "anadir", "libro": "maquinaria.ghost"})
    assert [b["archivo"] for b in h["saga"]["libros"]] == ["valdemora.ghost", "maquinaria.ghost"] and len(
        h["avisos"]
    ) == 3
    assert 'libro "../maquinaria.ghost"' in (copia.carpeta.raiz / "sagas" / "s.saga").read_text(encoding="utf-8")
    assert any(
        a["clase"] == "saga" and a["saga"] == "sagas/s.saga" for a in copia.historias.ver("maquinaria.ghost")["avisos"]
    )


def test_un_libro_solo_no_avisa_de_lo_que_explica_otro(copia):
    c = copia.carpeta.raiz
    (c / "a.ghost").write_text(
        'historia "A"\npersonaje Ana\nhilo carta "¿Quién escribió la carta?" abierto "sigue"\n'
        'escena 1 "x"\n  presentes Ana\n  abre carta\n',
        "utf-8",
    )
    b = (
        'historia "B"\npersonaje Ana\nhilo carta "¿Quién escribió la carta?"\nhilo otro "¿Y esto?"\n'
        'escena 1 "y"\n  presentes Ana\n  avanza otro\n  cierra carta\n'
    )
    (c / "b.ghost").write_text(b, "utf-8")
    motivos = lambda: [a["motivo"] for a in copia.historias.ver("b.ghost")["avisos"] if a["clase"] == "hueco"]
    assert len(motivos()) == 2  # sin saga, avisa de los dos hilos
    (c / "ab.saga").write_text('saga "AB"\nlibro "a.ghost"\nlibro "b.ghost"\n', "utf-8")
    assert len(motivos()) == 1 and "¿Y esto?" in motivos()[0]
    assert copia.historias.ver("b.ghost")["sagas"] == [
        {"archivo": "ab.saga", "libro": 2, "titulo": "AB", "resuelve": 1}
    ]
    # en el editor también, con el texto todavía sin guardar
    d = copia.editor.comprobar({"archivo": "b.ghost", "ghost": b.replace("  avanza otro\n", ""), "md": None})
    assert not [x for x in d["diagnosticos"] if x["clase"] == "hueco"]
    r = Arnes(c).comprobar("b")
    assert [a["motivo"] for a in r["avisos"] if "carta" in a["motivo"]] == [] and not r["compila"]
    (c / "a.ghost").write_text("personaje\n", "utf-8")  # si la saga no se puede leer, el libro avisa de todo lo suyo
    assert len(motivos()) == 2


def test_quien_llega_nuevo_puede_saber_un_secreto_viejo():
    uno = 'personaje Ana\nsecreto x "algo"\nsabe Ana x\nescena 1 "a"\n  cuando 2000\n  presentes Ana\n  revela Ana x a Ana\n'
    dos = 'personaje Ana\npersonaje Eva\nsecreto x "algo"\nsabe Eva x\nescena 1 "b"\n  cuando 2001\n  presentes Eva\n  menciona Eva x\n'
    _, _, avisos = unida({"uno.ghost": uno.replace("  revela Ana x a Ana\n", ""), "dos.ghost": dos})
    assert not any("Eva" in a.motivo for a in avisos)
    _, _, avisos = unida(
        {
            "uno.ghost": uno.replace("  revela Ana x a Ana\n", "").replace(
                "personaje Ana\n", "personaje Ana\npersonaje Eva\n"
            ),
            "dos.ghost": dos,
        }
    )
    assert any("Eva no sabe «algo»" in a.motivo for a in avisos)  # si ya estaba y nadie se lo contó, sí


def test_un_libro_puede_empezar_por_un_trasfondo():
    uno = 'personaje Ana\npersonaje Eva\nobjeto anillo de Ana\nescena 1 "a"\n  cuando 2000\n  presentes Ana, Eva\n  muestra anillo\n'
    dos = (
        'personaje Ana\npersonaje Eva\nobjeto anillo de Ana\ntrasfondo t "regalo"\n  cuando 2001\n  presentes Ana, Eva\n'
        '  da Ana anillo a Eva\nescena 1 "b"\n  cuando 2002\n  presentes Eva\n  usa Eva anillo\n'
    )
    assert unida({"uno.ghost": uno, "dos.ghost": dos})[2] == []
    _, _, avisos = unida(
        {"uno.ghost": uno, "dos.ghost": dos.replace("objeto anillo de Ana", "lugar Nada\nobjeto anillo en Nada")}
    )
    assert any("anillo" in a.motivo for a in avisos)


def test_unir_nombres_no_toca_las_citas():
    assert (
        referencias.renombrar('presenta Clara | "Clara Ibarra"', {"Clara Ibarra": "Clara", "Clara": "Ana"})
        == 'presenta Ana | "Clara Ibarra"'
    )


def test_el_ultimo_libro_que_nombra_un_hilo_tiene_que_cerrarlo():
    uno = 'personaje Ana\nhilo h "¿Quién?" abierto "se cierra en el segundo"\nescena 1 "a"\n  presentes Ana\n  abre h\n'
    dos = 'personaje Ana\nhilo h "¿Quién?"\nescena 1 "b"\n  presentes Ana\n  cierra h\n'
    assert unida({"uno.ghost": uno, "dos.ghost": dos})[2] == []
    _, _, avisos = unida({"uno.ghost": uno, "dos.ghost": dos.replace("  cierra h\n", "")})
    assert [a.clase for a in avisos] == ["abierto"] and "¿Quién?" in avisos[0].motivo


def test_nombres_parecidos_segun_lo_que_son():
    a = 'personaje "Eulalia Bringas"\nlugar Casa\nlugar Estación\n'
    b = 'personaje "Señora Bringas"\nlugar "Casa de Otilia"\nlugar Estacion\n'
    s = formato.leer('saga "x"\nlibro "a.ghost"\nlibro "b.ghost"\n')
    q = quien.quien_es_quien(s, {1: lectura.leer(a), 2: lectura.leer(b)})
    assert q["personaje"][0]["parecido"] == "Señora Bringas"
    assert [f["parecido"] for f in q["lugar"]] == [None, "Estacion", None, "Estación"]


def dudas(textos, extra="", prosas=None):
    s = formato.leer('saga "Prueba"\n' + "".join(f'libro "{r}"\n' for r in textos) + extra)
    u = union.unir(s, textos)
    return [
        x[:3]
        for x in quien.tocayos(
            u, Nucleo(union.leer_unida(u)), {b.numero: lectura.leer(textos[b.ruta]) for b in u.libros}, prosas
        )
    ]


COCHERO = 'personaje Rodrigo\npersonaje Leandro\nescena 1 "a"\n  cuando 1880-03\n  presentes Rodrigo, Leandro\n'
TENIENTE = 'personaje Rodrigo nace 1878-03\nescena 1 "b"\n  cuando 1899\n  presentes Rodrigo\n'


def test_pregunta_si_son_dos_personas_por_la_edad():
    libros = {"a.ghost": COCHERO, "b.ghost": TENIENTE}
    ((quien, numero, motivo),) = dudas(libros)
    assert (quien, numero) == ("Rodrigo", 1) and motivo.startswith("Rodrigo tendría 2 años en la escena L1-1")
    assert dudas(libros, "distinto Rodrigo en 1\n") == dudas(libros, "mismo Rodrigo en 1\n") == []  # ya lo ha dicho
    assert (
        dudas({**libros, "a.ghost": COCHERO.replace("Rodrigo\n", "Rodrigo nace 1878-03\n", 1)}) == []
    )  # es una criatura
    assert dudas({**libros, "a.ghost": COCHERO.replace("1880-03", "1890")}) == []  # doce años: puede ser él
    assert "tendría 1" in dudas({**libros, "a.ghost": COCHERO.replace("1880-03", "1990")})[0][2]  # más de cien


def test_pregunta_si_son_dos_personas_por_el_apellido():
    libros = {
        r: 'personaje Rodrigo\npersonaje Clara\nescena 1 "a"\n  presentes Rodrigo, Clara\n'
        for r in ("a.ghost", "b.ghost", "c.ghost")
    }
    prosas = {
        1: "Entró Rodrigo Peña. Clara Luz reía.",
        2: "—Rodrigo —dijo Clara. Rodrigo Montealbán calló.",
        3: "Rodrigo Montealbán y Clara Luz bailaban.",
    }
    assert dudas(libros, prosas=prosas) == [
        ("Rodrigo", 1, "En el libro 1 es Rodrigo Peña y en el libro 2, Rodrigo Montealbán")
    ]
    assert [x[:2] for x in dudas({r: libros[r] for r in ("a.ghost", "b.ghost")}, prosas=prosas)] == [("Rodrigo", 2)]
    assert dudas(libros, "mismo Rodrigo en 1\n", prosas) == dudas(libros, prosas={1: "Entró Rodrigo Peña."}) == []


def test_lo_que_dice_el_escritor_de_un_tocayo_sigue_a_su_libro():
    t = cambia("seguro", nombre="Clara Ibarra", numero=2)
    assert (
        formato.leer(t).seguros == {2: {"Clara Ibarra"}} and cambia("seguro", t, nombre="Clara Ibarra", numero=2) == t
    )
    assert formato.leer(cambia("orden", t, orden=[2, 1, 3])).seguros == {1: {"Clara Ibarra"}}
    assert formato.leer(cambia("quitar", t, numero=2)).seguros == {}
    s = formato.leer(cambia("distinto", t, nombre="Clara Ibarra", numero=2))  # cambia de idea
    assert s.seguros == {} and "Clara Ibarra" in s.distintos[2]
    assert formato.leer(cambia("separar", t, nombre="Odette")).seguros == {2: {"Clara Ibarra"}}
    with pytest.raises(ErrorGhost, match="es otro en el libro 2"):
        cambia("seguro", nombre="Ana", numero=2)
    with pytest.raises(ErrorGhost, match="no hay libro 9"):
        formato.leer('saga "x"\nlibro "a.ghost"\nmismo Ana en 9\n')


DOS_CAMINOS = RAIZ / "dos-caminos"


@pytest.mark.skipif(not DOS_CAMINOS.is_dir(), reason="sin la saga de ejemplo")
def test_los_dos_caminos(tmp_path):
    """Siete libros, uno anterior al primero, con gente que cambia de nombre: todo encaja, y lo que se rompe se ve."""
    shutil.copytree(DOS_CAMINOS, tmp_path / "s", ignore=shutil.ignore_patterns(".*"))
    t = Taller(tmp_path)
    h = t.historias.ver("s/dos-caminos.saga")
    assert h["saga"]["error"] is None and h["avisos"] == [] and len(h["escenas"]) == 29
    for b in h["saga"]["libros"]:
        assert t.historias.ver(b["archivo"])["avisos"] == []
    quien = {f["id"]: f["libros"] for f in h["saga"]["quien"]["principal"]["personaje"]}
    assert (
        quien["Narrador"][6] == ["Emilio"]
        and quien["Urrutia"][2] == ["Leandro"]
        and quien["Rodrigo·L2"] == {2: ["Rodrigo"]}
    )
    for archivo, antes, despues, aviso in (
        (
            "5-fabian.md",
            ':: presentes Narrador, Marina, "Señora Bringas"',
            ':: presentes Refugio, Narrador, Marina, "Señora Bringas"',
            "Refugio está en la escena 3",
        ),
        ("5-fabian.md", "[[descubre Narrador fabián]]", "", "Narrador no sabe «Don Fabián ama a los hombres"),
        ("3-muelle.md", "[[cierra dama]]", "", "¿Quién es la dama de rosa?"),
    ):
        f = tmp_path / "s" / archivo
        bueno = f.read_text(encoding="utf-8")
        assert antes in bueno
        f.write_text(bueno.replace(antes, despues, 1), encoding="utf-8")
        assert any(aviso in a["motivo"] for a in t.historias.ver("s/dos-caminos.saga")["avisos"]), aviso
        f.write_text(bueno, encoding="utf-8")
    # dos que se llaman igual: si nadie lo ha dicho, lo pregunta; no es un aviso
    assert h["saga"]["dudas"] == []
    f = tmp_path / "s" / "dos-caminos.saga"
    bueno = f.read_text(encoding="utf-8")
    f.write_text(bueno.replace("distinto Rodrigo en 2\n", ""), encoding="utf-8")
    h = t.historias.ver("s/dos-caminos.saga")
    (d,) = h["saga"]["dudas"]
    assert h["avisos"] == [] and (d["nombre"], d["numero"], d["escena"], d["archivo"]) == (
        "Rodrigo",
        2,
        "2",
        "s/2-urrutia.ghost",
    )
    assert "podría ser dos personas" in Asistente(t, "s/dos-caminos.saga").consultas.avisos()
    assert 'distinto "Rodrigo" en 2' in Arnes(tmp_path / "s").saga("dos-caminos")["quiza_dos_personas"][0]
    h = t.pantalla_saga.cambiar({"archivo": "s/dos-caminos.saga", "accion": "seguro", "nombre": "Rodrigo", "numero": 2})
    assert h["saga"]["dudas"] == [] and "mismo Rodrigo en 2" in f.read_text(encoding="utf-8")
    f.write_text(bueno.replace("distinto Casa en 4\n", ""), encoding="utf-8")
    assert [a["pista"] for a in t.historias.ver("s/dos-caminos.saga")["avisos"]] == [SEPARALOS]
    f.write_text(bueno, encoding="utf-8")
    # se le encuentra por cualquiera de sus nombres, en el buscador y al preguntar
    assert [x["id"] for x in t.grafos.buscar({"archivo": "s/dos-caminos.saga", "q": "emilio"})] == [
        "personaje:Narrador"
    ]
    a = Asistente(t, "s/dos-caminos.saga")
    assert (
        menciones.identificador(a.novela, "Emilio")
        == menciones.identificador(a.novela, "personaje:Emilio")
        == "personaje:Narrador"
    )
    assert "En los libros 6 y 7 se llama Emilio" in a.consultas.consultar("ver", {"que": "Emilio"})
    # la ficha dice quién acaba con cada objeto y llama a un trasfondo por su título, no «escena celaya»
    assert "Al final lo tiene Olaya" in a.consultas.consultar("ver", {"que": "objeto:partitura"})
    assert "Muere en el trasfondo «Muere Rodrigo cubriendo la retirada» de «La última tarde»" in a.consultas.consultar(
        "ver", {"que": "Rodrigo"}
    )

    miradas = []

    def entrada(pregunta):  # lo que recibe el modelo antes de contestar
        a.consultas.miradas.clear()
        return Pistas(pregunta, a.novela, a.consultas, miradas.append).texto()

    x = entrada("¿el cochero rodrigo es el amigo del narrador?")
    assert "2 personas distintas" in x and "Rodrigo, del libro 2. Así sale por primera vez: «Rodrigo, su cochero" in x
    x = entrada("¿Cómo muere Rodrigo?")
    assert (
        "Lo mataron dos semanas después" in x
        and miradas[-1] == "Lee la escena 1 del libro 7 y «Muere Rodrigo cubriendo la retirada»"
    )
    assert sorted(["L7-celaya", "L7-2", "L7-1"], key=a.novela.puesto) == ["L7-1", "L7-celaya", "L7-2"]
    x = entrada("¿Cómo se llama el narrador?")
    assert "dice «Emilio» es en la escena 1 del libro 6: «—Ya duérmase, Emilio —dijo.»" in x
    x = entrada(
        "¿Llega a saber el narrador que su abuela estaba enferma?"
    )  # «su abuela» es Refugio, y el secreto, el suyo
    assert "«abuela» es Refugio" in x and "Refugio sabe que está enferma" in x and "quién es Otilia" not in x
    x = entrada("¿Con quién se casó la hija de Otilia?")
    assert "«hija» es Beatriz" in x and "Rodrigo [personaje:Rodrigo] esposo de Beatriz" in x
    assert (
        "por cuándo pasan, van así: 2, 1, 3, 4, 5, 6, 7." in a.novela.catalogo()
        and "(entre 1879 y 1881)" in a.novela.catalogo()
    )
    assert "Entre 1879 y 1881" in a.consultas.consultar("ver", {"que": "libro:2"})
    assert "más reciente:\n- Libro 2. Un amor de Leandro Urrutia: entre 1879 y 1881" in entrada(
        "¿Qué libro pasa antes?"
    )
    entrada("¿Qué le regala Rodrigo a Marina?")
    assert menciones.sin_mirar(a.novela, "Le da un abanico en la escena 2 del libro 3.", a.consultas.miradas) == [
        "L3-2"
    ]  # si la nombra, hay que mirarla
    x = entrada("¿Qué tendría que releer si Refugio no muriera?")
    assert "Relee después · 3 escenas" in x and miradas[-1] == "Mira qué depende de la escena 2 del libro 4"
    enlaces = [
        x
        for fila in menciones.trozos(a.novela, "Emilio va a ver a Leandro Urrutia.")
        for x in fila
        if isinstance(x, dict)
    ]
    assert enlaces == [{"t": "Emilio", "ir": "personaje:Narrador"}, {"t": "Leandro Urrutia", "ir": "personaje:Urrutia"}]


def test_la_saga_dice_que_libro_se_contradice_solo(tmp_path):
    """Si la muerte y la reaparición están en el mismo libro, no es un aviso «entre libros»: lo dice la tarjeta del libro."""
    shutil.copytree(RAIZ / "dos-caminos", tmp_path / "s")
    t = Taller(tmp_path)
    assert not any(b["contradicciones"] for b in t.historias.ver("s/dos-caminos.saga")["saga"]["libros"])
    f = tmp_path / "s" / "7-tarde.md"
    f.write_text(
        f.read_text(encoding="utf-8").replace(":: presentes Emilio, Jacinta", ":: presentes Emilio, Jacinta, Rodrigo"),
        encoding="utf-8",
    )
    motivo = "Rodrigo está en la escena 4, pero ya ha muerto en el trasfondo «Muere Rodrigo cubriendo la retirada»"
    h = t.historias.ver("s/dos-caminos.saga")
    assert h["avisos"] == [] and [b["contradicciones"] for b in h["saga"]["libros"]] == [[]] * 6 + [[motivo]]
    assert [a["motivo"] for a in t.historias.ver("s/7-tarde.ghost")["avisos"]] == [motivo]
    dice = Asistente(t, "s/dos-caminos.saga").consultas.avisos()
    assert f"Contradicción dentro del libro 7, «La última tarde»: {motivo}." in dice and "No hay ninguna" not in dice


def test_un_trasfondo_se_dice_por_su_titulo():
    fuera = {"L4-muerte": Escena("L4-muerte", "Muere Leandro", None, fuera=True)}
    di = lambda x, propio=None: referencias.legible(x, {4: "La casa"}, propio, fuera)
    assert di("pero ya ha muerto en la L4-muerte") == "pero ya ha muerto en el trasfondo «Muere Leandro» de «La casa»"
    assert (
        di("La escena L4-muerte pasa después de la escena L4-2", 4)
        == "El trasfondo «Muere Leandro» pasa después de la escena 2"
    )
    assert di("lo tiene Ana (escena L4-muerte)") == "lo tiene Ana (trasfondo «Muere Leandro» de «La casa»)"
    assert (
        referencias.con_trasfondos("«la muerte de Ana» en la escena 3", {"muerte": "«X»"})
        == "«la muerte de Ana» en la escena 3"
    )
