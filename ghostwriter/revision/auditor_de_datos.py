"""¿Sale de lo que ha contado el autor lo que da por cierto una carta, una noticia o un anuncio?

Las cifras y los nombres los mira `textos/los_datos.py`, sin IA. Esto es lo otro: «mi mujer trabaja a media jornada desde
hace varios años», cuando el autor no ha dicho desde cuándo. Y donde la IA explica cosas de todos, si ella misma se las cree: lo
que escribe deprisa, al preguntárselo aparte, a menudo sabe que es falso. Son opiniones del modelo, y puede equivocarse.
"""

from __future__ import annotations

import itertools
import re

from ghostwriter.ia import ollama
from ghostwriter.ia.ollama import MODELO
from ghostwriter.manuscrito import anotaciones, prosa
from ghostwriter.revision import segunda_opinion
from ghostwriter.revision.auditor_de_fuentes import APOYA, CORTA, MAXIMO, PIDE_FUENTE
from ghostwriter.textos import firmas, lo_pedido, los_datos

LO_DE_ANTES = 6000  # letras de las partes anteriores de un manual que se le enseñan
PASO = re.compile(r"\s*\d+[.)] ")
DE_LO_QUE_HACE_FALTA = re.compile(r"\s*[-•] ")  # «- Un cubo», en un manual
NO_ANADE = 0.5  # por debajo, el modelo cree que la frase trae algo de más
ES_VERDAD = 0.5  # por debajo, el propio modelo cree que lo que dice es falso
COMPRUEBALO = "compruébalo"  # solo lo puede resolver el autor: no se le pide a la IA que lo arregle
NO_LO_HAS_DICHO = "Esto se da por cierto y no está en los datos: quítalo, o di solo lo que se sabe"
LO_DICE_LA_IA = "Esto lo dice la IA, no tú: compruébalo antes de darlo por bueno"
PARECE_FALSO = "parece falso"
SUYOS = (los_datos.NO_LO_HAS_DICHO, PARECE_FALSO, COMPRUEBALO)
NO_SE_LO_CREE = "Al preguntárselo aparte, la IA cree que esto es falso: {} Dilo como es, o quítalo"


def sale_de(frase, datos, modelo=MODELO, estricto=False):
    """Si lo que dice una frase sale de los datos. `estricto`: y no añade nada, ni un adorno."""
    if not datos or segunda_opinion.lo_apoya(frase, datos, modelo) < APOYA:
        return False
    return not estricto or segunda_opinion.no_anade_nada(frase, datos, modelo) >= NO_ANADE


def repasar(lectura, texto, historia, modelo=MODELO, antes=""):
    """Si el texto casi no ha cambiado: lo que ya se dijo de las frases que siguen, y lo que haya que decir de las nuevas."""
    ahora = {frase for frase, _ in _frases(texto, historia.genero)}
    viejas = {frase for frase, _ in _frases(lectura["texto"], historia.genero)}
    siguen = [uno for uno in lectura["hallazgos"] if uno["tipo"] in SUYOS and uno["cita"] in ahora]
    return [*siguen, *auditar(texto, historia, modelo, antes, ya_miradas=viejas)]


def que_falla(frase, de_que_va, entero):
    """Lo que la IA ve mal en algo que ha explicado ella misma; "" si se lo cree, o si no hay ninguna que sepa."""
    sabe = ollama.el_que_sabe()
    if sabe is None or segunda_opinion.es_verdad(frase, sabe, de_que_va, entero) >= ES_VERDAD:
        return ""
    return segunda_opinion.que_falla(frase, sabe, de_que_va, entero)


def auditar(texto, historia, modelo=MODELO, antes="", ya_miradas=()):
    """Hallazgos de una parte escrita: lo que da por cierto y no ha dicho el autor. Lo que explica la IA, de lo que menos se cree a
    lo que más: si no cabe todo, que salga lo peor. `antes`: las partes anteriores; en un manual, un paso depende de ellas."""
    datos = [dato for dato, _ in historia.aportado]
    datos += [f"{firmas.con_articulo(papel)} es {uno.quien}" for papel, uno in historia.firmantes.items()]
    solo_lo_suyo, puestas, explicado = los_datos.sale_todo_del_autor(historia.genero), 0, []
    del_autor = los_datos.como_habla(historia)  # en un artículo la IA explica cosas, pero de él solo lo que ha dicho
    tal_cual = {dato.strip(" .") for dato in datos}
    estricto = historia.genero.cuenta_una_vida
    for frase, es_un_paso in _frases(texto, historia.genero):
        if puestas == MAXIMO:
            return
        if frase in ya_miradas:
            continue
        if not es_un_paso:
            if len(frase.split()) < CORTA or los_datos.HUECO.search(frase) or frase.strip(" .") in tal_cual:
                continue
            if segunda_opinion.da_un_hecho(frase, modelo) < PIDE_FUENTE or sale_de(frase, datos, modelo, estricto):
                continue
            if solo_lo_suyo or del_autor and los_datos.habla_del_autor(frase):
                puestas += 1
                yield {"tipo": los_datos.NO_LO_HAS_DICHO, "motivo": NO_LO_HAS_DICHO, "cita": frase}
                continue
        explicado.append((frase, es_un_paso))
    por_pasos = lo_pedido.va_por_pasos(historia.genero)
    entero = anotaciones.limpiar(f"{antes[-LO_DE_ANTES:]}\n\n{texto}" if por_pasos else texto).strip()
    yield from itertools.islice(_si_se_lo_cree(explicado, historia, entero), MAXIMO - puestas)


def _si_se_lo_cree(explicado, historia, entero):
    """Los hallazgos de lo que explica la IA, de lo que menos se cree a lo que más. Se le pregunta todo junto: suele ser otro
    modelo que el que revisa, y cargarlo tarda."""
    sabe = ollama.el_que_sabe()
    creidas = [
        (segunda_opinion.es_verdad(frase, sabe, historia.titulo, entero) if sabe else ES_VERDAD, frase, es_un_paso)
        for frase, es_un_paso in explicado
    ]
    for cuanto, frase, es_un_paso in sorted(creidas, key=lambda una: una[0]):
        falla = cuanto < ES_VERDAD and segunda_opinion.que_falla(frase, sabe, historia.titulo, entero)
        if falla:
            yield {"tipo": PARECE_FALSO, "motivo": NO_SE_LO_CREE.format(falla), "cita": frase}
        elif not es_un_paso:  # que se comprueben los pasos, uno a uno, ya lo dice `los_datos.py`
            yield {"tipo": COMPRUEBALO, "motivo": LO_DICE_LA_IA, "cita": frase}


def _frases(texto, genero):
    """[(frase, si es un paso de un manual)]. Lo que hace falta para seguirlo es una lista de cosas: no afirma nada."""
    por_pasos = lo_pedido.va_por_pasos(genero)
    for renglon in anotaciones.limpiar(texto).split("\n"):
        if por_pasos and DE_LO_QUE_HACE_FALTA.match(renglon):
            continue
        es_un_paso = por_pasos and bool(PASO.match(renglon))
        for frase in prosa.frases(renglon):
            yield frase, es_un_paso
