"""Las palabras del plan que no existen, o que van sin su tilde: «el atracaje», «Telegrafo».

Se miran antes de pensar los capítulos: lo que está mal en el plan sale mal en todo el libro, y como sale en muchas escenas, la revisión
ya no lo ve raro.
"""

from __future__ import annotations

import re

from ghostwriter.escritor.novela.nombres import fichas_de, plano
from ghostwriter.escritor.novela.nombres_propios import mal_escritos
from ghostwriter.ia.esquemas import TXT, obj
from ghostwriter.revision import ortografia

# Lo que se le recuerda a quien escribe en cada escena. Lo demás no compensa mirarlo: es más de medio segundo por palabra
SALEN_SIEMPRE = (("secretos", "que"), ("preguntas", "pregunta"), ("preguntas", "respuesta"), ("objetos", "que_es"))
SE_PARECEN = 3  # letras del principio que comparten la mala y la buena
CORRIGE = """Un autor ha escrito una palabra que no existe, y tú dices cuál quería poner: una sola palabra, que exista, distinta de la suya, con
sus tildes y en minúsculas. En JSON."""
FRASES = 3  # de las que sale, con cuántas se prueba


def escribir_bien(plan, idea, modelo):
    """El plan con sus palabras bien escritas. Lo que ha escrito el autor no se toca. A los sitios, solo se les pone la tilde."""
    conocidas = ortografia.palabras(idea.entera.lower())
    sitios = " ".join(str(ficha.get("nombre")) for ficha in fichas_de(plan, "lugares")).lower()
    salen = {palabra: [f"Pasa en el {palabra}."] for palabra in ortografia.palabras(sitios) - conocidas}
    de_sitio = set(salen)
    for frase in (str(ficha.get(campo) or "") for clase, campo in SALEN_SIEMPRE for ficha in fichas_de(plan, clase)):
        for palabra in ortografia.palabras(frase) - conocidas:
            salen.setdefault(palabra, []).append(frase)
    malas = [palabra for palabra, frases in salen.items() if not modelo.esta_bien_escrita(palabra, frases[0])]
    buenas = {palabra: _la_que_es(palabra, salen[palabra], palabra in de_sitio, modelo) for palabra in malas}
    cambian = mal_escritos(plan, idea.entera, modelo)
    for mala, buena in buenas.items():
        if buena:
            cambian.update({mala: buena, mala.capitalize(): buena.capitalize()})
    return {clave: _cambiado(que, cambian) for clave, que in plan.items()}


def _la_que_es(palabra, frases, es_un_sitio, modelo):
    """La que quería poner, si queda bien en todas sus frases. Con una delante dice «atracado», y con otra, «atraque»."""
    for frase in frases[:FRASES]:
        hueco = frase.replace(palabra, "____")
        pide = f"NO EXISTE: {palabra}\nLA FRASE, CON SU HUECO: {hueco}\nLA FRASE, COMO LA ESCRIBIÓ: {frase}"
        mensajes = [{"role": "system", "content": CORRIGE}, {"role": "user", "content": pide}]
        buena = str(modelo.datos(mensajes, obj(palabra=TXT), 30).get("palabra") or "").strip().lower()
        if not _vale(palabra, buena, es_un_sitio):
            continue
        nuevas = [una.replace(palabra, buena) for una in frases]
        if es_un_sitio or not any(modelo.suena_raro(una) for una in nuevas):
            return buena
    return ""


def _vale(palabra, buena, es_un_sitio):
    if buena == palabra or not buena.isalpha():
        return False
    return plano(buena) == plano(palabra) if es_un_sitio else plano(buena)[:SE_PARECEN] == plano(palabra)[:SE_PARECEN]


def _cambiado(que, buenas):
    """Lo mismo, con las palabras buenas en todas partes: un sitio se nombra también donde están las cosas."""
    if isinstance(que, dict):
        return {clave: _cambiado(uno, buenas) for clave, uno in que.items()}
    if isinstance(que, list):
        return [_cambiado(uno, buenas) for uno in que]
    if not isinstance(que, str):
        return que
    for mala, buena in buenas.items():
        que = re.sub(rf"\b{mala}\b", buena, que)
    return que
