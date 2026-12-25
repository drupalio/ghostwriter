"""Un texto con los datos repartidos por partes (una biografía, un contrato, un vídeo): si cada una cuenta todo lo suyo y nada
de lo de otra.

Sin IA, por las palabras que comparten: «mi padre conducía un camión» cuenta «mi padre tenía un camión». Las cifras y los
nombres que faltan los dice `los_datos.py`; esto ve lo demás: «…para el entierro de mi abuelo».
"""

from __future__ import annotations

import re

from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.manuscrito import anotaciones, partes, prosa
from ghostwriter.manuscrito.avisos import Aviso, del_texto
from ghostwriter.textos import cronologia, los_datos

YA_CONTADO = "ya contado"  # una parte vuelve a contar lo de otra
RAIZ = 4  # letras: «conducir» y «conducía», «vendo» y «vende»
SE_PARECE, POCO, DE_QUE_HABLAR = 0.6, 0.3, 3
CORTES = re.compile(r"[,;:()]|\b(?:y|e|pero|porque|para|aunque|cuando)\b", re.I)
NO_DICEN_NADA = frozenset(
    "algo alli ante anos aqui aquel aquella cada como cual cuando desde donde durante ella ellas ellos entonces entre eran esta "
    "estaba estan este esto estos fueron habia hace hacia hasta luego mientras mucho nada otra otro para pero porque sido siempre "
    "siendo sobre solo suyo tambien tanto tenia tiene toda todas todo todos tras unas unos".split()
)


def comprobar(historia, md):
    """[Aviso]"""
    leido = anotaciones.en_blanco(md or "")
    return [*_lo_que_falta(historia, md or "", leido), *_lo_de_otra(historia, md or "", leido)]


def sin_contar(dato, texto):
    """[«el entierro de mi abuelo»]: los trozos de un dato de los que un texto no dice ni una palabra."""
    dichas = _raices(texto)
    trozos = [trozo.strip(" .") for trozo in CORTES.split(dato)]
    return [trozo for trozo in trozos if _raices(trozo) and not _raices(trozo) & dichas]


def de_otra(historia, parte, frase):
    """La parte que ya cuenta lo que dice esta frase, o None."""
    if historia.firmantes:  # un contrato vuelve a nombrar lo mismo en varias cláusulas
        return None
    cuenta = _raices(frase) - _raices(historia.vida.quien if historia.vida else "")
    suyos = [dato for dato, hecho in historia.aportado if hecho.escena in (None, parte)]
    if len(cuenta) < DE_QUE_HABLAR or any(_cuanto(cuenta, dato) >= POCO for dato in suyos):
        return _por_sus_anios(historia, parte, frase)
    otras = [
        (_cuanto(cuenta, dato), hecho.escena) for dato, hecho in historia.aportado if hecho.escena not in (None, parte)
    ]
    parecido, otra = max(otras, default=(0, None))
    return otra if parecido >= SE_PARECE else _por_sus_anios(historia, parte, frase)


def _lo_que_falta(historia, md, leido):
    de_cada_una = {parte: leido[desde:hasta] for parte, desde, hasta in partes.tramos(md)}
    fichas = " ".join(f"{papel} {firmante.quien}" for papel, firmante in historia.firmantes.items())
    for dato, hecho in historia.aportado:
        texto = de_cada_una.get(hecho.escena, "")
        if not texto.strip() or dato.startswith(los_datos.NO_SE_CUENTAN):
            continue
        for trozo in sin_contar(dato, f"{texto} {fichas}"):
            if not los_datos.tiene_algo(trozo):  # eso ya lo dice `los_datos`
                yield Aviso(
                    los_datos.SIN_USAR, f"No has contado «{trozo}», que está en tus datos", [hecho], hecho.escena
                )


def _lo_de_otra(historia, md, leido):
    for parte, desde, hasta in partes.tramos(md):
        vistas = set()
        for m in re.finditer(r"\w[^\n]*", leido[desde:hasta]):
            for frase in prosa.frases(m[0]):
                donde = leido.find(frase, desde + m.start(), hasta)
                otra = de_otra(historia, parte, frase) if donde >= 0 and frase not in vistas else None
                vistas.add(frase)
                if otra in historia.escenas:
                    motivo = f"Esto ya lo cuenta «{historia.escenas[otra].titulo}»"
                    yield del_texto(YA_CONTADO, motivo, parte, md, leido, donde, donde + len(frase))


def _por_sus_anios(historia, parte, frase):
    """Una frase que solo habla de años que son de otra parte."""
    nombra, de_cada_una = set(cronologia.anios(frase)), {}
    for dato, hecho in historia.aportado:
        de_cada_una.setdefault(hecho.escena, set()).update(cronologia.anios(dato))
    if not nombra or nombra & (de_cada_una.get(parte, set()) | de_cada_una.get(None, set())):
        return None
    return next((otra for otra, sus in de_cada_una.items() if otra not in (None, parte) and nombra <= sus), None)


def _cuanto(cuenta, dato):
    """De 0 a 1: cuánto de lo que cuenta una frase está en ese dato."""
    return len(cuenta & _raices(dato)) / len(cuenta)


def _raices(texto):
    """Con qué empieza cada palabra que dice algo, y las cifras."""
    palabras = re.findall(r"\w+", llano(texto))
    return {
        palabra if palabra.isdigit() else palabra[:RAIZ]
        for palabra in palabras
        if palabra.isdigit() or len(palabra) >= RAIZ and palabra not in NO_DICEN_NADA
    }
