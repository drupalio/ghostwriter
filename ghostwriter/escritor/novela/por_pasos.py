"""El plan de un libro largo, por pasos: el armazón, los capítulos y las escenas. Cada uno solo decide lo suyo."""

from __future__ import annotations

from dataclasses import replace

from ghostwriter.catalogo.piezas import PLANEAR
from ghostwriter.escritor.novela.armazon import cerrar, cuando_empieza
from ghostwriter.escritor.novela.asiento import asentar
from ghostwriter.escritor.novela.bien_escrito import escribir_bien
from ghostwriter.escritor.novela.capitulos import TRAZA, contar_el_libro, lo_que_toca, trazar
from ghostwriter.escritor.novela.escaleta import CADA_UNA, Escaleta
from ghostwriter.escritor.novela.nombres import fichas_de
from ghostwriter.escritor.novela.repaso import repasar
from ghostwriter.escritor.novela.textos import QUIEN, reparto
from ghostwriter.lenguaje.instrucciones import HUECO, con_reglas
from ghostwriter.textos.hace_anos import con_su_ano

YO = "primera persona"


def desarrollar(
    armazon, esquema, idea, genero, modelo, decir, semilla=1, quien="un novelista", de_mas="", se_parte=True
):
    """`esquema`: el del plan de su oficio. `de_mas`: lo que hay que saber además para planear cada escena. `se_parte`: si no,
    las escenas van todas juntas, que un relato no tiene capítulos."""
    idea = replace(idea, texto=con_su_ano(idea.texto, cuando_empieza(armazon)))
    armazon = escribir_bien(cerrar(armazon, idea, modelo), idea, modelo)
    plan = repasar(asentar(armazon, idea), idea, modelo)
    toca = lo_que_toca(plan, *reparto(idea.escenas))
    decir("  Los capítulos…")
    traza = con_reglas(TRAZA.replace(QUIEN, quien), genero, PLANEAR)
    voz = genero.configuracion().valores.get("voz")
    siempre_el = YO in f"{voz.es if voz else ''} {idea.entera}".casefold()  # si lo cuenta él, no hay escenas sin él
    plan = trazar(plan, idea, toca, traza, modelo, semilla, siempre_el)
    cada_una = con_reglas(CADA_UNA.replace(QUIEN, quien).replace(HUECO, de_mas + HUECO), genero, PLANEAR)
    escaleta = Escaleta(plan, toca, esquema, cada_una, contar_el_libro(plan, idea), modelo, semilla)
    capitulos = []
    for capitulo in plan["capitulos"]:
        decir(f"  Las escenas de «{capitulo['titulo']}»…")
        capitulos.append({"titulo": capitulo["titulo"], "escenas": escaleta.las_de(capitulo)})
    if not se_parte:
        capitulos = [{**capitulos[0], "escenas": [escena for uno in capitulos for escena in uno["escenas"]]}]
    entero = {**plan, "personajes": [*plan["personajes"], *fichas_de(plan, "ausentes")], "capitulos": capitulos}
    return {clave: que for clave, que in entero.items() if clave not in ("ausentes", "empieza")}
