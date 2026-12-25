"""¿Sale de lo que ha contado el autor lo que da por cierto una carta, una noticia o un anuncio?

Las cifras y los nombres los mira `textos/los_datos.py`, sin IA. Esto es lo otro: «mi mujer trabaja a media jornada desde
hace varios años», cuando el autor no ha dicho desde cuándo. Es una opinión del modelo, y puede equivocarse.
"""

from __future__ import annotations

from ghostwriter.ia.ollama import MODELO
from ghostwriter.manuscrito import anotaciones, prosa
from ghostwriter.revision import segunda_opinion
from ghostwriter.revision.auditor_de_fuentes import APOYA, CORTA, MAXIMO, PIDE_FUENTE
from ghostwriter.textos import firmas, los_datos

NO_ANADE = 0.5  # por debajo, el modelo cree que la frase trae algo de más
COMPRUEBALO = "compruébalo"  # solo lo puede resolver el autor: no se le pide a la IA que lo arregle
NO_LO_HAS_DICHO = "Esto se da por cierto y no está en los datos: quítalo, o di solo lo que se sabe"
LO_DICE_LA_IA = "Esto lo dice la IA, no tú: compruébalo antes de darlo por bueno"


def sale_de(frase, datos, modelo=MODELO, estricto=False):
    """Si lo que dice una frase sale de los datos. `estricto`: y no añade nada, ni un adorno."""
    if not datos or segunda_opinion.lo_apoya(frase, datos, modelo) < APOYA:
        return False
    return not estricto or segunda_opinion.no_anade_nada(frase, datos, modelo) >= NO_ANADE


def auditar(texto, historia, modelo=MODELO):
    """Hallazgos de una parte escrita: lo que da por cierto y no ha dicho el autor."""
    datos = [dato for dato, _ in historia.aportado]
    datos += [f"{firmas.con_articulo(papel)} es {uno.quien}" for papel, uno in historia.firmantes.items()]
    solo_lo_suyo, puestas = los_datos.sale_todo_del_autor(historia.genero), 0
    del_autor = los_datos.como_habla(historia)  # en un artículo la IA explica cosas, pero de él solo lo que ha dicho
    tal_cual = {dato.strip(" .") for dato in datos}
    estricto = historia.genero.cuenta_una_vida
    for renglon in anotaciones.limpiar(texto).split("\n"):
        for frase in prosa.frases(renglon):
            if puestas == MAXIMO:
                return
            if len(frase.split()) < CORTA or los_datos.HUECO.search(frase) or frase.strip(" .") in tal_cual:
                continue
            if segunda_opinion.da_un_hecho(frase, modelo) < PIDE_FUENTE:
                continue
            if sale_de(frase, datos, modelo, estricto):
                continue
            puestas += 1
            if solo_lo_suyo or del_autor and los_datos.habla_del_autor(frase):
                yield {"tipo": los_datos.NO_LO_HAS_DICHO, "motivo": NO_LO_HAS_DICHO, "cita": frase}
            else:
                yield {"tipo": COMPRUEBALO, "motivo": LO_DICE_LA_IA, "cita": frase}
