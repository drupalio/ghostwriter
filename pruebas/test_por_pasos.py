"""El escritor por pasos: la IA propone y nada entra en la historia hasta que el autor lo aprueba. Con un modelo de
mentira, y sin la revisión de la IA (que tiene sus pruebas)."""

from __future__ import annotations

import copy
import io
import time
import urllib.error

import pytest
from test_escritor import Falso, plan

from ghostwriter.arnes import texto
from ghostwriter.escritor import por_pasos
from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.por_pasos import PorPasos
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.revision import misterios, segunda_opinion
from ghostwriter.revision.cuaderno import Cuaderno
from ghostwriter.taller.taller import Taller

IDEA = "Una carta sin firma hace volver a Elena al pueblo"
PROSA = (
    "{} cerró la puerta con dos vueltas de llave. En la calle olía a lluvia y a pan recién hecho. Un perro cruzó la "
    "plaza, se detuvo junto a la fuente y miró hacia arriba, donde alguien acababa de encender una lámpara. Nadie más "
    "pasó por allí hasta que dieron las ocho en el reloj del ayuntamiento."
)


class Banco:
    """Una carpeta con una historia recién creada y el escritor por pasos."""

    def __init__(self, tmp_path, monkeypatch):
        self.monkeypatch, self.carpeta = monkeypatch, tmp_path
        self.taller = Taller(tmp_path)
        self.taller.historias.crear({"titulo": "Carta"})
        self.pasos = PorPasos(self.taller)
        self.archivo = "carta.ghost"

    def modelo(self, *planes, **mas):
        falso = Falso(planes, **mas)
        self.monkeypatch.setattr(ollama, "charlar", falso)
        return falso

    def pide(self, accion, **datos):
        """Lo que contesta la app cuando la IA termina, si se puso a trabajar."""
        self.pasos.hacer({"archivo": self.archivo, "accion": accion, **datos})
        return self.esperar()

    def esperar(self):
        for _ in range(400):
            if not self.taller.tareas.leyendo:
                return self.pasos.ver(self.archivo)
            time.sleep(0.02)
        raise AssertionError("la IA no termina")

    def leer(self, extension):
        return (self.carpeta / f"carta.{extension}").read_text(encoding="utf-8")

    def aprobar(self, vista, **mas):
        return self.pide("aprobar", textos={parte["escena"]: parte["texto"] for parte in vista["por_aprobar"]}, **mas)

    def con_plan(self, **mas):
        """Hasta la primera escena por aprobar."""
        self.pide("empezar", idea=IDEA, escenas=2, **mas)
        return self.pide("aprobar")


@pytest.fixture
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)
    # la revisión con IA, hecha y sin nada que decir
    monkeypatch.setattr("ghostwriter.revision.auditor.auditar_anotaciones", lambda *a: [])
    monkeypatch.setattr("ghostwriter.revision.auditor.auditar_omisiones", lambda *a: [])
    monkeypatch.setattr("ghostwriter.revision.auditor.auditar_adelantos", lambda *a: [])
    monkeypatch.setattr("ghostwriter.revision.critico.criticar", lambda *a: [])
    return Banco(tmp_path, monkeypatch)


def como(vista):
    return [parte["como"] for parte in vista["partes"]]


def test_del_encargo_al_texto_aprobando_cada_paso(banco):
    banco.modelo(plan())
    antes = banco.leer("ghost")
    vista = banco.pide("empezar", idea=IDEA, escenas=2)
    assert vista["como"] == "espera" and vista["plan"]["problemas"] == []
    assert vista["plan"]["plan"]["titulo"] == "Carta"  # el título es el del autor
    assert banco.leer("ghost") == antes  # nada hasta que se aprueba

    vista = banco.pide("aprobar")
    assert list(lectura.leer(banco.leer("ghost")).escenas) == ["1", "2"]
    assert como(vista) == ["por aprobar", "falta"] and vista["plan"] is None
    parte = vista["por_aprobar"][0]
    assert parte["titulo"] == "La estación" and "::" not in parte["texto"] and parte["avisos"] == []
    assert texto.partir(banco.leer("md")) == {}

    vista = banco.aprobar(vista)
    assert como(vista) == ["escrita", "por aprobar"]
    assert ":: cuando 2024-11-02 18:00" in texto.partir(banco.leer("md"))["1"]
    assert any("(Marcos ha vendido la casa)" in cosa for cosa in vista["por_aprobar"][0]["cuenta"])

    vista = banco.aprobar(vista)
    assert como(vista) == ["escrita", "escrita"] and vista["por_aprobar"] == [] and vista["como"] == "espera"
    nucleo = banco.taller.historias.ver("carta.ghost")
    assert [aviso for aviso in nucleo["avisos"] if aviso["clase"] == "choque"] == []


def test_lo_aprobado_lleva_los_cambios_del_autor_y_se_deshace(banco):
    banco.modelo(plan())
    vista = banco.con_plan()
    vista = banco.pide("aprobar", textos={"1": "Elena bajó del tren.\n\nNo había nadie."}, sigue=False)
    assert "**1.** Elena bajó del tren.\n\nNo había nadie.\n\n:: cuando" in banco.leer("md")
    assert como(vista) == ["escrita", "falta"] and vista["como"] == "espera"
    banco.taller.cambios.cambiar({"archivo": "carta.ghost", "accion": "deshacer"})
    assert texto.partir(banco.leer("md")) == {}


def test_la_revision_del_borrador_sirve_en_la_historia(banco):
    banco.modelo(plan())
    banco.aprobar(banco.con_plan(), sigue=False)
    historia, prosas = lectura.leer(banco.leer("ghost")), texto.partir(banco.leer("md"))
    assert Cuaderno(banco.carpeta, "carta", historia, prosas).abiertos("1")[1] == []


def test_pedir_cambios_en_el_plan_y_en_una_escena(banco):
    otro = plan(lambda p: p["capitulos"][0]["escenas"][0].update(titulo="El andén"))
    f = banco.modelo(plan(), otro)
    banco.pide("empezar", idea=IDEA, escenas=2)
    vista = banco.pide("cambiar", peticion="que empiece en el andén")
    assert vista["plan"]["plan"]["capitulos"][0]["escenas"][0]["titulo"] == "El andén"
    assert "que empiece en el andén" in f.recibidos[-1]["mensajes"][-1]["content"]

    vista = banco.pide("aprobar")
    f.prosas = [PROSA.format("Elena")]
    vista = banco.pide("cambiar", escena="1", peticion="que no llore")
    pedido = [r["mensajes"] for r in f.recibidos if r["formato"] is None][-1]
    assert "que no llore" in pedido[-1]["content"] and pedido[-2]["role"] == "assistant"
    assert vista["por_aprobar"][0]["texto"].startswith("Elena cerró la puerta")
    assert como(vista) == ["por aprobar", "falta"] and texto.partir(banco.leer("md")) == {}


def test_si_la_ia_devuelve_lo_mismo_se_le_insiste_y_si_no_se_dice(banco):
    f = banco.modelo(plan())
    vista = banco.con_plan()
    igual, distinta = vista["por_aprobar"][0]["texto"], PROSA.format("Elena")
    f.prosas = [igual, distinta]
    vista = banco.pide("cambiar", escena="1", peticion="que no llore")
    assert vista["por_aprobar"][0]["texto"].startswith("Elena cerró la puerta")
    f.prosas = [vista["por_aprobar"][0]["texto"]] * 2
    vista = banco.pide("cambiar", escena="1", peticion="que no llore")
    assert "no ha cambiado nada" in vista["error"]
    assert vista["por_aprobar"][0]["texto"].startswith("Elena cerró la puerta")


def test_otra_version_no_repite_la_semilla(banco):
    semillas = []
    f = banco.modelo(plan())
    vista = banco.con_plan()
    banco.monkeypatch.setattr(ollama, "charlar", lambda *a, semilla=1, **k: semillas.append(semilla) or f(*a, **k))
    banco.pide("rehacer", escena="1")
    primera = semillas[0]
    semillas.clear()
    vista = banco.pide("rehacer", escena="1")
    assert semillas[0] != primera and len(vista["por_aprobar"]) == 1


def test_lo_que_corrige_el_autor_se_guarda_aunque_no_apruebe(banco):
    f = banco.modelo(plan())
    banco.con_plan()
    vista = banco.pide("corregir", textos={"1": "Elena bajó del tren."})
    assert vista["por_aprobar"][0]["texto"] == "Elena bajó del tren." and texto.partir(banco.leer("md")) == {}
    with pytest.raises(ErrorGhost, match="separadores"):
        banco.pide("corregir", textos={"1": "Uno.\n\n***\n\nDos."})
    assert banco.pasos.ver("carta.ghost")["por_aprobar"][0]["texto"] == "Elena bajó del tren."
    # lo que se pide cambiar es lo suyo, y si la nueva no le gusta vuelve a la de antes
    f.prosas = [PROSA.format("Elena")]
    vista = banco.pide("cambiar", escena="1", peticion="que no llore")
    pedido = [r["mensajes"] for r in f.recibidos if r["formato"] is None][-1]
    assert pedido[-2]["content"] == "Elena bajó del tren."
    assert vista["por_aprobar"][0]["hay_anterior"]
    assert banco.pide("anterior", escena="1")["por_aprobar"][0]["texto"] == "Elena bajó del tren."
    assert banco.pide("anterior", escena="1")["por_aprobar"][0]["texto"].startswith("Elena cerró la puerta")
    with pytest.raises(ErrorGhost, match="vacía"):
        banco.pide("aprobar", textos={"1": " "})


def test_quien_sale_sin_estar_en_el_plan(banco):
    """La IA mete a alguien en la escena: se avisa, y el autor puede decir que sí está."""
    banco.modelo(plan())
    banco.con_plan()
    vista = banco.pide("corregir", textos={"1": "Elena bajó del tren. Marcos la esperaba. Marcos no sonrió."})
    assert vista["por_aprobar"][0]["ausentes"] == ["Marcos"]
    with pytest.raises(ErrorGhost, match="no es un personaje"):
        banco.pide("presente", escena="1", personaje="Nadie")
    vista = banco.pide("presente", escena="1", personaje="Marcos")
    assert vista["por_aprobar"][0]["ausentes"] == []
    banco.pide("aprobar", sigue=False)
    assert ":: presentes Elena, Marcos" in banco.leer("md")
    vista = banco.pide("seguir")
    vista = banco.pide("corregir", textos={"2": "Nadie abrió la puerta."})
    assert set(vista["por_aprobar"][0]["sin_nombrar"]) == {"Elena", "Marcos"}


def test_un_plan_que_no_cuadra_se_ensena_y_el_autor_decide(banco):
    malo = plan(
        lambda p: p["capitulos"][0]["escenas"][1].update(
            revelaciones=[{"quien": "Elena", "secreto": "venta", "a": "Marcos"}]
        )
    )
    banco.modelo(*[copy.deepcopy(malo)] * 5)
    vista = banco.pide("empezar", idea=IDEA, escenas=2)
    assert "no consta cómo lo supo" in vista["plan"]["problemas"][0]
    with pytest.raises(ErrorGhost, match="no cuadra"):
        banco.pide("aprobar")
    assert lectura.leer(banco.leer("ghost")).escenas == {}
    vista = banco.pide("aprobar", aunque_choque=True)
    assert como(vista) == ["por aprobar", "falta"]


def test_el_autor_corrige_el_plan_antes_de_aprobarlo(banco):
    banco.modelo(plan())
    corregido = banco.pide("empezar", idea=IDEA, escenas=2)["plan"]["plan"]
    corregido["capitulos"][0]["escenas"][0].update(titulo="El último tren", que_pasa="Elena llega de noche.")
    vista = banco.pide("aprobar", plan=corregido)
    assert vista["por_aprobar"][0]["titulo"] == "El último tren"
    assert "# qué pasa: Elena llega de noche." in banco.leer("ghost")


@pytest.mark.parametrize("parar, llega", [("capitulo", ["por aprobar"] * 2), ("duda", ["escrita"] * 2)])
def test_cuando_se_para(banco, parar, llega):
    banco.modelo(plan())
    assert como(banco.con_plan(parar=parar)) == llega


def test_si_duda_se_para_aunque_se_le_haya_dicho_que_siga(banco):
    banco.monkeypatch.setattr(
        "ghostwriter.revision.auditor.auditar_anotaciones",
        lambda *a: [{"tipo": "auditor", "motivo": "el texto no cuenta que Elena llega", "cita": "", "linea": 1}],
    )
    banco.modelo(plan())
    vista = banco.con_plan(parar="duda")
    assert como(vista) == ["por aprobar", "falta"]
    assert vista["por_aprobar"][0]["hallazgos"][0]["tipo"] == "auditor"


def test_con_mucho_por_pulir_no_entra_sola(banco):
    critica = [
        {"tipo": "relleno", "motivo": f"sobra {n}", "cita": f"cita {n}"} for n in range(por_pasos.MUCHO_POR_PULIR)
    ]
    for lectura_del_critico in ("criticar", "repasar"):  # ni a la primera, ni al ver si se ha arreglado
        banco.monkeypatch.setattr(f"ghostwriter.revision.critico.{lectura_del_critico}", lambda *a: critica)
    banco.modelo(plan())
    assert como(banco.con_plan(parar="duda")) == ["por aprobar", "falta"]


def test_lo_calcado_de_otra_escena_se_ensena_y_no_entra_solo(banco):
    banco.modelo(plan(), prosas=[PROSA.format("Elena")] * 12)
    vista = banco.con_plan(parar="duda")
    assert como(vista) == ["escrita", "por aprobar"]
    assert vista["por_aprobar"][0]["hallazgos"][0]["motivo"] == "Repite casi igual una frase de la escena 1"


def test_parar_y_seguir_otro_dia(banco):
    f = banco.modelo(plan(), prosas=[PROSA.format("Elena"), PROSA.format("Marcos")])
    banco.pide("empezar", idea=IDEA, escenas=2, parar="capitulo")

    def y_parar(*a, **k):
        banco.pasos.hacer({"archivo": "carta.ghost", "accion": "parar"})
        return f(*a, **k)

    banco.monkeypatch.setattr(ollama, "charlar", y_parar)
    vista = banco.pide("aprobar")
    assert vista["como"] == "parada" and como(vista) == ["por aprobar", "falta"]  # lo escrito no se tira

    banco.monkeypatch.setattr(ollama, "charlar", f)
    banco.pasos = PorPasos(banco.taller)  # la app se cerró y se ha vuelto a abrir
    assert como(banco.pide("seguir")) == ["por aprobar", "por aprobar"]


def test_si_la_app_se_cerro_a_medias_sale_parada(banco):
    banco.modelo(plan())
    banco.con_plan()
    with banco.pasos._mesa("carta.ghost").estado.cambiar() as estado:
        estado["como"] = "pensando"
    assert banco.pasos.ver("carta.ghost")["como"] == "parada"


def test_si_la_ia_falla_se_dice_y_no_se_pierde_nada(banco):
    f = banco.modelo(plan())
    vista = banco.con_plan()

    def falla(*a, **k):
        raise ollama.SinIA("no puedo hablar con Ollama")

    banco.monkeypatch.setattr(ollama, "charlar", falla)
    vista = banco.aprobar(vista)
    assert vista["como"] == "error" and "Ollama" in vista["error"] and como(vista) == ["escrita", "falta"]
    banco.monkeypatch.setattr(ollama, "charlar", f)
    assert como(banco.pide("seguir")) == ["escrita", "por aprobar"]


def test_cuenta_lo_que_el_autor_cambia_mientras_tanto(banco):
    f = banco.modelo(plan())
    vista = banco.con_plan()
    ruta = banco.carpeta / "carta.ghost"
    ruta.write_text(banco.leer("ghost").replace('escena 2 "La casa"', 'escena 2 "La casa vacía"'), encoding="utf-8")
    vista = banco.aprobar(vista)
    assert vista["por_aprobar"][0]["titulo"] == "La casa vacía"
    assert "«La casa vacía»" in f.recibidos[-1]["mensajes"][1]["content"]
    # y si el autor la escribe a mano, la de la IA sobra
    md = banco.carpeta / "carta.md"
    md.write_text(banco.leer("md") + "\n**2.** Esto lo he escrito yo.\n", encoding="utf-8")
    assert como(banco.pasos.ver("carta.ghost")) == ["escrita", "escrita"]
    with pytest.raises(ErrorGhost, match="ya no está por aprobar"):
        banco.aprobar(vista)


def test_no_pisa_las_fichas_ni_el_texto_del_autor(banco):
    ruta = banco.carpeta / "carta.ghost"
    ruta.write_text(banco.leer("ghost") + "personaje Ana nace 1980\n", encoding="utf-8")
    assert "ya tiene fichas" in banco.pasos.ver("carta.ghost")["no_puede"]
    with pytest.raises(ErrorGhost, match="ya tiene fichas"):
        banco.pide("empezar", idea=IDEA, escenas=2)


def test_escribe_solo_lo_que_falta_y_deja_lo_demas_como_estaba(banco):
    """Una historia del autor, sin números en el texto y con notas suyas."""
    banco.modelo()
    (banco.carpeta / "carta.ghost").write_text(
        'historia "Carta"\nmanuscrito "carta.md"\npersonaje Ana nace 1980\nlugar Casa\n\ncapitulo "Uno"\n'
        'escena 1 "Llega"\n  cuando 2020-01-01\n  presentes Ana\n\ncapitulo "Dos"\nescena 2 "Se va"\n'
        "  cuando 2020-01-02\n  en Casa\n  presentes Ana\n",
        encoding="utf-8",
    )
    (banco.carpeta / "carta.md").write_text("# Carta\n\n## Uno\n\nAna llegó.\n", encoding="utf-8")
    f = banco.modelo(prosas=[PROSA.format("Ana")])
    vista = banco.pide("empezar", idea="")
    assert como(vista) == ["escrita", "por aprobar"]
    pedido = f.recibidos[0]["mensajes"][1]["content"]
    assert "Dónde: Casa." in pedido and "En la escena están: Ana." in pedido
    banco.aprobar(vista)
    assert banco.leer("md").startswith("# Carta\n\n## Uno\n\n**1.** Ana llegó.\n\n## Dos\n\n**2.** Ana cerró la puerta")


def test_en_una_historia_de_word_no_escribe(banco):
    ruta = banco.carpeta / "carta.ghost"
    ruta.write_text('historia "Carta"\nmanuscrito "carta.md" desde "carta.docx"\nescena 1 "A"\n', encoding="utf-8")
    assert "se escribe en Word" in banco.pasos.ver("carta.ghost")["no_puede"]
    with pytest.raises(ErrorGhost, match="Word"):
        banco.pide("empezar")


# El sitio de cada escena en el texto

PLAN = (
    'historia "T"\nmanuscrito "t.md"\ncapitulo "A"\nescena 1 "a"\nescena 2 "b"\ncapitulo "B"\nescena 3 "c"\n'
    'escena 4 "d"\n'
)


@pytest.mark.parametrize(
    "md, escena, queda",
    [
        ("# T\n", "1", "# T\n\n## A\n\n**1.** x\n"),
        ("", "1", "# T\n\n## A\n\n**1.** x\n"),
        ("# T\n\n## A\n\n**1.** uno\n", "2", "# T\n\n## A\n\n**1.** uno\n\n**2.** x\n"),
        (
            "# T\n\n## A\n\n*Un lema.*\n\n**1.** uno\n\n## B\n\n*Otro.*\n\n**4.** cuatro\n",
            "3",
            "# T\n\n## A\n\n*Un lema.*\n\n**1.** uno\n\n## B\n\n*Otro.*\n\n**3.** x\n\n**4.** cuatro\n",
        ),
        (
            "# T\n\n## A\n\n**1.** uno\n\n## B\n\n**4.** cuatro\n",
            "2",
            "# T\n\n## A\n\n**1.** uno\n\n**2.** x\n\n## B\n\n**4.** cuatro\n",
        ),
    ],
)
def test_cada_escena_en_su_sitio(md, escena, queda):
    assert texto.insertar(md, lectura.leer(PLAN), escena, "x") == queda


def test_no_se_mete_donde_no_debe():
    historia = lectura.leer(PLAN)
    with pytest.raises(ErrorGhost, match="ya tiene texto"):
        texto.insertar("# T\n\n**1.** uno\n", historia, "1", "x")
    with pytest.raises(ErrorGhost, match="no declara"):
        texto.insertar("# T\n\n**9.** nueve\n", historia, "1", "x")
    with pytest.raises(ErrorGhost, match="separadores"):
        texto.insertar("# T\n", historia, "1", "x\n\n***\n\ny")


def test_las_acciones_de_la_tabla_estan_todas():
    assert set(por_pasos.ACCIONES) == {
        "empezar", "aprobar", "cambiar", "presente", "anterior", "corregir", "rehacer", "seguir", "parar", "ajustar",
        "descartar", "refutar", "contestar", "no_hace_falta",
    }  # fmt: skip


# Quién escribe


BUENO, RAPIDO = ollama.QUE_ESCRIBEN


@pytest.mark.parametrize(
    "hay, escriben",
    [({BUENO, RAPIDO, "llama3:latest"}, [BUENO, RAPIDO]), ({RAPIDO}, [RAPIDO]), (set(), [RAPIDO])],
)
def test_escribe_el_mejor_de_los_que_hay(monkeypatch, hay, escriben):
    monkeypatch.setattr(ollama, "instalados", lambda: hay)
    assert ollama.los_que_escriben() == escriben


def test_si_el_modelo_se_queda_en_bucle_es_una_respuesta_a_medias(monkeypatch):
    def se_atasca(*_, **__):
        dicho = io.BytesIO(b'{"error":"prediction aborted, token repeat limit reached"}')
        raise urllib.error.HTTPError("", 500, "", {}, dicho)

    monkeypatch.setattr(ollama.RED, "open", se_atasca)
    assert Modelo(BUENO).datos([{"role": "user", "content": "hola"}], {}, 100) == {}
    with pytest.raises(ollama.Cortada):
        ollama.pedir("", "", {}, BUENO)


def test_el_autor_elige_quien_escribe(banco, monkeypatch):
    monkeypatch.setattr(segunda_opinion, "cabe_en", lambda *_: 1.0)
    monkeypatch.setattr(segunda_opinion, "lo_cuenta", lambda *_: 0.0)
    monkeypatch.setattr(segunda_opinion, "esta_bien_escrita", lambda *_: 1.0)
    monkeypatch.setattr(segunda_opinion, "se_contradice", lambda *_: 0.0)
    monkeypatch.setattr(misterios, "buscar", lambda *_: [])
    monkeypatch.setattr(ollama, "instalados", lambda: {BUENO, RAPIDO})
    vista = banco.pide("ajustar")
    assert [uno["modelo"] for uno in vista["escriben"] if uno["este"]] == [BUENO]
    banco.modelo(plan())
    vista = banco.pide("empezar", idea=IDEA, escenas=2, modelo=RAPIDO)
    assert [uno["modelo"] for uno in vista["escriben"] if uno["este"]] == [RAPIDO]
    assert banco.pide("ajustar", modelo="gpt")["escriben"] == vista["escriben"]
    monkeypatch.setattr(ollama, "instalados", lambda: {BUENO})  # si lo quita, escribe el que quede
    assert banco.pide("ajustar")["escriben"] == [{"modelo": BUENO, "dice": ollama.QUE_ESCRIBEN[BUENO], "este": True}]
