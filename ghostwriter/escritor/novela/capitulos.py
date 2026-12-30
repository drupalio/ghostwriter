"""Los capítulos de un libro largo, uno a uno y en orden, sobre su armazón.

Pedidos de una vez, el modelo hace una visita por capítulo: el protagonista pregunta a uno, luego a otro, y el último se lo
cuenta todo. Aquí cada uno tiene su función, y qué se sabe en cuál lo decide el programa.
"""

from __future__ import annotations

from ghostwriter.escritor.novela.a_su_tiempo import poner_a_su_tiempo
from ghostwriter.escritor.novela.cosas import IGUAL
from ghostwriter.escritor.novela.en_su_sitio import Sitios
from ghostwriter.escritor.novela.entonces import anos_de, que_edad
from ghostwriter.escritor.novela.nombres import fichas_de
from ghostwriter.escritor.novela.repetidos import ya_hechos
from ghostwriter.escritor.novela.textos import QUIEN, reparto
from ghostwriter.ia.esquemas import TXT, lista, obj, uno_de
from ghostwriter.ia.ollama import Cortada

EL_PRIMERO = (
    "algo rompe la rutina, y el protagonista se mete donde no le llaman. Al acabar ya no puede hacer como si nada"
)
EN_MEDIO = (
    "una pista que parecía buena lleva a un sitio equivocado, porque alguien ha mentido",
    "quien quiere lo contrario pasa a la acción: se lleva algo, amenaza, compra a alguien o llega antes",
    "el protagonista se equivoca, y lo paga otra persona",
    "dos que no se entendían tienen que ayudarse, y no sale gratis",
    "alguien de confianza lo sabía desde el principio, y se sabe",
    "llega alguien de fuera, y lo que parecía decidido ya no lo está",
)
EL_PENULTIMO = "se pierde lo que se había ganado, y en el peor momento se sabe lo que nadie quería saber"
EL_ULTIMO = "hay que elegir, y elegir cuesta algo. Lo que se decide se hace, y se ve cómo queda cada uno"
INTERVIENEN = 3
INTENTOS = 3  # si no lo acaba
OTRA_VEZ = 2  # veces que se le pide otro capítulo, si en el suyo se vuelve a hacer lo de antes
YA_HECHO = "\nEsto ya ha pasado, y no puede volver a pasar, ni con otros ni con otra cosa: {antes}"
AL_REVES = "\nEl libro no puede acabar así, que es lo contrario de lo decidido: {decidido}"
UN_PASO = 90  # tokens, más o menos
TRAZA = f"""Eres {QUIEN} que planea {{clase}}. Ya está decidido quién sale y qué se oculta. Te van pidiendo los capítulos de uno en uno, en orden.
Devuelve solo el que se te pide, en JSON.
- «paso_1», «paso_2»…: lo que pasa en cada una de sus escenas, en orden. «donde»: el lugar. «quien»: el que hace algo, y no siempre es el
  protagonista. «que»: una o dos frases cortas, en presente: qué hace allí, y qué pasa con eso, sin explicar para qué sirve. Todo pasa en
  ese lugar. Si en ese paso se sabe algo, se dice entero: quién lo confiesa o dónde lo pone, y qué es.
- Cada paso sale del anterior, y en ninguno pasa lo mismo que en otro, ni en este capítulo ni en los de antes.
- Que pasen cosas, no que se pregunten. Quien busca se cuela, sigue a alguien, encuentra, rompe, llega tarde; y a quien no le conviene se
  mueve por su cuenta. De cada capítulo, un solo paso es una conversación entre dos. Pasear, observar o recordar no es un paso: tras
  cada uno, algo está de otra manera.
- «intervienen»: los que hacen algo en él, además del protagonista. Que no sean siempre los mismos.
- «acaba»: lo que ha cambiado y ya no tiene vuelta atrás.
- «tiene»: quién lleva encima cada objeto cuando acaba el capítulo; «{IGUAL}», si nadie. Lo que alguien ha quitado o ha dado ya no lo tiene
  el de antes: en los capítulos que siguen, lo tiene el que se lo quedó.
- «desde»: el día que empieza, AAAA-MM-DD. «titulo»: dos o tres palabras que no valgan para otro libro; ni «El hallazgo» ni «Capítulo 1».
- Lo que todavía no se puede saber no se cuenta ni se insinúa.
{{reglas}}"""


def trazar(plan, idea, toca, sistema, modelo, semilla, siempre_el=False):
    """El plan, con sus capítulos y los pasos de cada uno, que son sus escenas: {«donde», «quien», «que», «sin_el»}. `toca`: lo que se
    sabe en cada una. `siempre_el`: si el protagonista está en todas."""
    capitulos, libro, hechos = [], contar_el_libro(plan, idea), []  # `hechos`: los pasos de los capítulos de antes
    cuantos, pasos = reparto(idea.escenas)
    sitios = Sitios(plan, modelo, libro)
    for n in range(cuantos):
        ausente = None if siempre_el else (n + 1) % 2  # cuál de sus pasos se hace sin él: el segundo, o el primero
        forma = _forma(plan, _donde_puede_ser(plan, capitulos, cuantos, pasos), ausente, toca[n * pasos :])
        pide = _pide(plan, capitulos, cuantos, toca[n * pasos :], pasos, ausente)
        mejor = None  # (cuántas cosas falla, el capítulo)
        for vez in range(1 + OTRA_VEZ):
            mensajes = [{"role": "system", "content": sistema}, {"role": "user", "content": f"{libro}\n\n{pide}"}]
            capitulo = _pedir(modelo, mensajes, forma, pasos, semilla + n + 50 * vez)
            suyos = [{**_con_su_nombre(capitulo.pop(f"paso_{k + 1}")), "sin_el": k == ausente} for k in range(pasos)]
            peros = [YA_HECHO.format(antes=antes) for antes in ya_hechos(suyos, hechos, modelo)]
            if n + 1 == cuantos and al_reves(plan, suyos[-1]["que"], modelo):
                peros.append(AL_REVES.format(decidido=lo_decidido(plan)))
            if mejor is None or len(peros) < mejor[0]:
                mejor = len(peros), {**capitulo, "pasos": suyos}
            if not peros:
                break
            pide += "".join(peros)
        no_vuelve = {*_llenos(plan, capitulos, cuantos * pasos), *_han_salido(capitulos)[-1:]}
        sitios.colocar(mejor[1]["pasos"], no_vuelve)
        poner_a_su_tiempo(plan, mejor[1]["pasos"], toca[n * pasos :], modelo)
        capitulos.append(mejor[1])
        hechos += [paso["que"] for paso in mejor[1]["pasos"]]
    return {**plan, "capitulos": capitulos}


def contar_el_final(plan):
    """Lo que tiene de distinto la última escena. Sin decirlo, el libro acababa con otra confesión."""
    el, decidido = fichas_de(plan, "personajes")[0]["nombre"], lo_decidido(plan)
    return (
        f"Con esto acaba el libro: {el} hace lo que ha decidido, se ve qué le cuesta y cómo queda cada uno. Todo se sabe ya: nadie "
        "confiesa, descubre ni explica nada."
        + (f" Lo que ha decidido, y no hace lo contrario: {decidido}" if decidido else "")
    )


def lo_decidido(plan):
    """La última pregunta del libro, que es la que decide el final, con su respuesta."""
    ultima = next(reversed(fichas_de(plan, "preguntas")), {})
    return f"{ultima.get('pregunta')} {ultima['respuesta']}" if ultima.get("respuesta") else ""


def al_reves(plan, que, modelo):
    """Si en lo último que pasa se hace lo contrario de lo decidido: Amparo denunciaba el robo, y acababa firmando la venta."""
    decidido = lo_decidido(plan)
    return bool(decidido) and not modelo.acaba_como_se_decidio(que, decidido)


def _con_su_nombre(paso):
    """«Se cuela en el aula», sin decir que es Hugo, y la escena se lo daba siempre a la protagonista."""
    quien, que = paso["quien"], paso["que"]
    return {**paso, "que": que if quien in que.split(".")[0] else f"{quien} {que[:1].lower()}{que[1:]}"}


def _forma(plan, lugares, ausente, toca):
    """`toca`: lo que se sabe en cada paso, desde el primero de este capítulo hasta el último del libro. Lo averigua el protagonista, que
    es también quien cierra: su rival descubría el secreto a solas, y el libro acababa con el gerente delante de la lápida."""
    gente = [ficha["nombre"] for ficha in fichas_de(plan, "personajes")]

    def hacen(k):
        if k == ausente:
            return gente[1:]
        siempre_el = ausente is None  # lo que cuenta él lo ha vivido él
        es_suyo = siempre_el or toca[k]["secretos"] or toca[k]["responde"] or k + 1 == len(toca)
        return gente[:1] if es_suyo else gente

    return obj(
        titulo=TXT,
        desde=TXT,
        intervienen={**lista(uno_de(gente), len(gente)), "minItems": min(INTERVIENEN, len(gente))},
        **{
            f"paso_{k + 1}": obj(donde=uno_de(suyos), quien=uno_de(hacen(k)), que=TXT)
            for k, suyos in enumerate(lugares)
        },
        acaba=TXT,
        tiene=obj(**{ficha["clave"]: uno_de([IGUAL, *gente]) for ficha in fichas_de(plan, "objetos")}),
    )


def _donde_puede_ser(plan, capitulos, cuantos, pasos):
    """[los lugares entre los que elegir en cada paso]: ninguno se repite en el capítulo, ni es el último del de antes, ni ha salido
    ya lo que le toca. Si hay bastantes, los del capítulo de antes tampoco: si puede, el modelo vuelve a los mismos cuatro."""
    lugares = [ficha["nombre"] for ficha in plan["lugares"]]
    han_salido, llenos = _han_salido(capitulos), _llenos(plan, capitulos, cuantos * pasos)
    quedan = sorted((uno for uno in lugares if uno not in llenos), key=han_salido.count)
    recientes = [paso["donde"] for paso in capitulos[-1]["pasos"]] if capitulos else []
    otros = [uno for uno in quedan if uno not in recientes]
    quedan = otros if len(otros) >= pasos else quedan
    grupos = min(pasos, len(quedan))
    if grupos < 2:
        return [lugares] * pasos
    unos = [quedan[(k + len(capitulos)) % grupos :: grupos] for k in range(grupos)]  # ni en el mismo orden
    if han_salido[-1:] and han_salido[-1] in unos[0]:
        unos = [*unos[1:], unos[0]]
    return [unos[k % grupos] for k in range(pasos)]


def _han_salido(capitulos):
    return [paso["donde"] for capitulo in capitulos for paso in capitulo["pasos"]]


def _llenos(plan, capitulos, escenas):
    """Los lugares que ya han salido lo que les toca."""
    han_salido, tope = _han_salido(capitulos), escenas // len(plan["lugares"]) + 1
    return {uno for uno in han_salido if han_salido.count(uno) >= tope}


def _pedir(modelo, mensajes, forma, pasos, semilla):
    for intento in range(INTENTOS):
        capitulo = modelo.datos(mensajes, forma, UN_PASO * (pasos + 4), 0.7, semilla + 100 * intento)
        if set(capitulo) >= set(forma["properties"]):
            return capitulo
    raise Cortada("el modelo no devolvió un capítulo completo")


def _pide(plan, capitulos, cuantos, toca, pasos, ausente):
    """`toca`: lo de las escenas que quedan, de esta en adelante."""
    n, el = len(capitulos), fichas_de(plan, "personajes")[0]["nombre"]
    antes = [contar_un_capitulo(uno, k) for k, uno in enumerate(capitulos, 1)]
    lineas = ["LOS CAPÍTULOS DE ANTES:", *(antes or ["Ninguno: es el primero."]), ""]
    lineas.append(
        f"AHORA, EL CAPÍTULO {n + 1} DE {cuantos}, con {pasos} pasos. Lo que hace en el libro: {_funcion(n, cuantos)}."
    )
    if n == 0 and plan.get("empieza"):
        lineas.append(f"El libro empieza el {plan['empieza']}.")
    lineas += [f"«{objeto}» lo tiene {quien}." for objeto, quien in _quien_lo_tiene(plan, capitulos).items()]
    if ausente is not None:
        lineas.append(f"En el paso {ausente + 1} no está {el}, ni se entera: es lo que hace otro por su cuenta.")
    if n + 1 == cuantos:
        lineas.append(f"El paso {pasos} es el último. {contar_el_final(plan)}")
    for paso, lo_suyo in enumerate(toca[:pasos], 1):
        lineas += [f"En el paso {paso}: {dicho}" for dicho in contar_lo_que_toca(plan, lo_suyo)]
    return "\n".join(lineas + contar_lo_que_se_calla(plan, toca[pasos:]))


def _quien_lo_tiene(plan, capitulos):
    """{objeto: quién lo lleva al empezar el capítulo que sigue}"""
    tiene = {ficha["clave"]: ficha.get("lo_tiene") for ficha in fichas_de(plan, "objetos")}
    for capitulo in capitulos:
        tiene |= {objeto: quien for objeto, quien in capitulo["tiene"].items() if quien != IGUAL}
    return {objeto: quien for objeto, quien in tiene.items() if quien}


def contar_un_capitulo(capitulo, n):
    pasos = " ".join(f"[{paso['donde']}] {paso['que']}" for paso in capitulo["pasos"])
    return f"{n}. «{capitulo['titulo']}», desde el {capitulo['desde']}. {pasos} Acaba así: {capitulo['acaba']}"


def contar_lo_que_toca(plan, toca):
    que, pregunta = _dichos(plan, "secretos", "que"), _dichos(plan, "preguntas", "pregunta")
    respuesta = _dichos(plan, "preguntas", "respuesta")
    return [
        *(f"El lector se empieza a preguntar: {pregunta[clave]}" for clave in toca["plantea"]),
        *(f"Se sabe por fin que {que[clave].rstrip('.')}." for clave in toca["secretos"]),
        *(
            f"Queda respondido, con todas las letras: {pregunta[clave]} {respuesta[clave]}".strip()
            for clave in toca["responde"]
        ),
    ]


def contar_lo_que_se_calla(plan, despues):
    """Los secretos que salen a la luz en las escenas de después, y lo que se responde en ellas."""
    que = _dichos(plan, "secretos", "que")
    pregunta, respuesta = _dichos(plan, "preguntas", "pregunta"), _dichos(plan, "preguntas", "respuesta")
    callados = [que[clave] for toca in despues for clave in toca["secretos"]]
    callados += [f"{pregunta[clave]} {respuesta[clave]}" for toca in despues for clave in toca["responde"]]
    return [f"Todavía no se puede saber: {callado.strip()}" for callado in callados]


def _dichos(plan, clase, campo):
    return {ficha["clave"]: str(ficha.get(campo) or "") for ficha in fichas_de(plan, clase)}


def contar_el_libro(plan, idea):
    """Lo que no cambia de un capítulo a otro ni de una escena a otra."""
    entonces = anos_de(idea.entera, *(ficha.get("fecha") for ficha in fichas_de(plan, "antes_del_libro")))
    gente = []
    for ficha in fichas_de(plan, "personajes"):
        edad = que_edad(ficha.get("nace"), entonces)
        psique = "".join(
            f" {verbo} {ficha[que]}." for verbo, que in (("Quiere", "deseo"), ("Teme", "miedo")) if ficha.get(que)
        )
        gente.append(f"- {ficha['nombre']}{f' ({edad})' if edad else ''}: {ficha.get('quien_es')}.{psique}")
    mundo = f"\nTODO PASA AQUÍ: {plan['mundo']}" if plan.get("mundo") else ""
    partes = {
        "QUIÉN SALE (el primero, el protagonista)": gente,
        "DE QUIÉN SE HABLA, SIN QUE SALGA": [
            f"- {uno['nombre']}: {uno.get('quien_es')}." for uno in fichas_de(plan, "ausentes")
        ],
        "LO QUE PASÓ ANTES DEL LIBRO": [
            f"- {uno.get('fecha')}: {uno.get('que')}." for uno in fichas_de(plan, "antes_del_libro")
        ],
        "LOS OBJETOS": [f"- {uno['clave']}: {uno.get('que_es')}." for uno in fichas_de(plan, "objetos")],
    }
    return "\n\n".join(
        [f"«{plan.get('titulo')}». LA IDEA DEL AUTOR: {idea.entera}{mundo}"]
        + ["\n".join([f"{titulo}:", *lineas]) for titulo, lineas in partes.items() if lineas]
    )


def _funcion(n, cuantos):
    if n == 0:
        return EL_PRIMERO
    if n + 1 == cuantos:
        return EL_ULTIMO
    if n + 2 == cuantos and cuantos > 3:
        return EL_PENULTIMO
    return EN_MEDIO[(n - 1) % len(EN_MEDIO)]


def lo_que_toca(plan, cuantos, pasos):
    """[{«secretos», «plantea», «responde»: claves}], de cada escena. No lo decide el modelo: lo dejaba todo para el final.

    Del segundo capítulo en adelante, y dentro de cada uno, hacia el final. El último secreto sale en el penúltimo capítulo,
    que en el último hay que hacer algo con él; y la última pregunta, en el último, antes de la escena que cierra el libro. En un
    capítulo, lo que se descubre y lo que responde van en la misma escena: en dos seguidas, el capataz confesaba dos veces."""
    toca = [{"secretos": [], "plantea": [], "responde": []} for _ in range(cuantos * pasos)]
    hasta = cuantos - 2 if cuantos > 3 else cuantos - 1
    for clase, donde, final in (("secretos", "secretos", hasta), ("preguntas", "responde", cuantos - 1)):
        claves = [ficha["clave"] for ficha in fichas_de(plan, clase)]
        capitulos = [final - round(lejos * (final - 1) / max(1, len(claves) - 1)) for lejos in range(len(claves))]
        suyas = [[] for _ in range(cuantos)]
        for clave, n in zip(claves, reversed(capitulos)):
            suyas[n].append(clave)
        for n, unas in enumerate(suyas):
            for lejos, clave in enumerate(reversed(unas)):
                toca[max(n * pasos, (n + 1) * pasos - 1 - lejos - (n + 1 == cuantos))][donde].insert(0, clave)
    for n, ficha in enumerate(fichas_de(plan, "preguntas")):
        toca[min(n, pasos - 1)]["plantea"].append(ficha["clave"])
    return toca
