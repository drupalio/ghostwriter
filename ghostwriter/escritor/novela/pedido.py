"""Lo que el modelo necesita para escribir una escena: el libro, los personajes, el plan y cómo está todo."""

from __future__ import annotations

import itertools
import re

from ghostwriter.escritor import encargo
from ghostwriter.escritor.novela.a_su_tiempo import lo_que_ignoran
from ghostwriter.escritor.novela.entonces import anos_de, que_edad
from ghostwriter.escritor.novela.textos import ACABA, CIERRA, EMPIEZA, POCO_CUERPO
from ghostwriter.lenguaje import fechas, horas
from ghostwriter.manuscrito import prosa
from ghostwriter.revision import continuidad, imagenes
from ghostwriter.textos import objetos

UN_PLAZO = 60  # días: con más, ya nadie lleva la cuenta
ENTERAS = 6  # escenas de las que se le recuerda todo; de las de más atrás, solo la primera frase de su plan
PSIQUE = {"deseo": "desea", "miedo": "teme"}


def pedido(historia, ghost, escena, estado, palabras):
    """`estado`: lo que dice el arnés de cómo está todo al empezar la escena, y la `idea` del autor si hay que callar algo."""
    describe = encargo.comentarios(ghost)
    gente = {persona["personaje"]: persona for persona in estado.get("gente", [])}
    presentes, donde, tiene_que_contar = _plan(historia, historia.escenas[escena], describe, encargo.respuestas(ghost))
    presentes = presentes or estado.get("presentes") or []
    if not donde and estado.get("lugar"):
        donde = [_donde(historia, estado["lugar"])]
    apuntes = encargo.bloque(ghost, escena)
    clase = historia.genero.configuracion().es
    lineas = [
        f"{clase[0].upper()}{clase[1:]}: «{historia.titulo}». {estado.get('idea') or describe.get('idea', '')}".strip()
    ]
    lineas += [f"Todo el libro pasa aquí: {describe['mundo']}"] if describe.get("mundo") else []
    lineas.append("")
    lineas += _personajes(historia, describe, gente, anos_de(apuntes.get("cuando"))[:1])
    lineas += _lo_fijo(historia)
    lineas += _hasta_ahora(historia, ghost, escena)
    de_que_va = f"{apuntes.get('que_pasa')} {' '.join(tiene_que_contar)}"
    lineas += _lista(
        "Lo que ya está hecho en el texto. No lo deshagas ni lo cuentes como si pasara ahora:",
        continuidad.recordar(estado.get("ya_hecho") or {}, de_que_va, historia.personajes),
    )
    lineas += ["", _cual_es(historia, escena)]
    if apuntes.get("cuando"):
        lineas.append(f"Cuándo: {_cuando(apuntes['cuando'])}.{_cuanto_ha_pasado(historia, ghost, apuntes['cuando'])}")
    lineas += donde
    if presentes:
        lineas.append(f"En la escena están: {', '.join(presentes)}. Nadie más aparece ni habla.")
        lineas.append(
            "Si se habla de alguien que aquí no tiene nombre, no se lo pongas: «aquel hombre», «el que falta»."
        )
    if apuntes.get("mientras"):
        lineas.append(
            f"Mientras tanto: {apuntes['mientras'].rstrip('.')}. Que se vea a lo largo de la escena, con otras palabras."
        )
    if apuntes.get("que_pasa"):
        lineas.append(f"Lo que pasa: {apuntes['que_pasa']}")
    lineas += _lista("Tiene que quedar contado:", tiene_que_contar)
    lineas += _estado(estado, [gente[personaje] for personaje in presentes if personaje in gente])
    lugar = _lugar_de(historia, escena) or estado.get("lugar")
    fuera = objetos.que_no_estan(historia, estado.get("objetos") or {}, presentes, lugar)
    lineas += _lo_que_no_esta(fuera, apuntes.get("que_pasa") or "")
    if conocidas := _ya_conocidas(historia, ghost, escena):
        lineas.append(
            f"El lector ya sabe cómo son estas cosas. Llámalas por su nombre, sin describirlas otra vez: {', '.join(conocidas)}."
        )
    lineas += _lista(
        "Fechas y cantidades que ya han salido, y que no cambian:", _aun_sin_decir(estado.get("cifras") or [], lineas)
    )
    lineas += _lista(
        "Imágenes que ya han salido demasiado. En esta escena, ninguna. No le cambies el nombre a las cosas, sino lo que se hace con ellas:",
        estado.get("gastadas"),
    )
    lo_suyo = f"{apuntes.get('que_pasa')} {apuntes.get('mientras')}"
    if palabras_de_siempre := imagenes.sin_las_de(estado.get("de_siempre") or [], lo_suyo):
        lineas += [f"Palabras que salen en todas las escenas. En esta, ni una: {', '.join(palabras_de_siempre)}."]
    if estado.get("anterior"):
        anterior = estado["anterior"]
        sin_quien = _no_estaban(historia, describe, anterior.get("escena"), presentes)
        lineas += ["", f"Así acaba la escena anterior («{anterior['titulo']}»){sin_quien}:", anterior["final"]]
        lineas += _no_sigue(historia, anterior.get("escena"), lugar)
    lineas += ["", *_aun_no_saben(historia, escena), *_como_empieza(historia, escena)]
    lineas += [f"Escribe la escena entera, de unas {palabras} palabras."]
    lineas += [] if historia.genero.se_representa else [POCO_CUERPO]  # en un guion, lo que se ve es lo que hay
    return "\n".join(lineas)


def _cuando(cuando):
    """Con el mes en palabras: con «1989-07-18», Damián entraba con el abrigo húmedo por el rocío, en julio y en Castilla."""
    fecha, _, hora = cuando.partition(" ")
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", fecha):
        return cuando
    mes = fechas.MESES[int(fecha[5:7]) - 1]
    son = f", a las {hora}, {horas.momento(hora)}" if horas.momento(hora) else ""
    return f"{fechas.en_palabras(fecha)}{son}. La ropa, la luz y el tiempo, de {mes}"


def _cuanto_ha_pasado(historia, ghost, cuando):
    """Los días que lleva el libro. En la primera escena le quedaban diez días para el informe, y en la 17, casi una semana después,
    también."""
    primera = encargo.bloque(ghost, next(iter(historia.escenas))).get("cuando") or ""
    dias = [uno.partition(" ")[0] for uno in (primera, cuando)]
    if not all(re.fullmatch(r"\d{4}-\d\d-\d\d", dia) for dia in dias):
        return ""
    pasan = (fechas.leer_fecha(dias[1])[0] - fechas.leer_fecha(dias[0])[0]).days
    if not 1 <= pasan <= UN_PLAZO:
        return ""
    son = "Ha pasado un día" if pasan == 1 else f"Han pasado {pasan} días"
    return f" {son} desde la primera escena: si había un plazo, queda menos."


def _no_sigue(historia, anterior, lugar):
    """La escena de la vía empezaba en el despacho en el que acababa la de antes, con quien ya no estaba."""
    fue = _lugar_de(historia, anterior)
    if not (fue and lugar) or fue == lugar:
        return []
    antes, ahora = (uno.replace("_", " ") for uno in (fue, lugar))
    return [f"Aquello fue en {antes}, y ya ha terminado. Esta pasa después y en otro sitio, en {ahora}: no la sigas."]


def _lugar_de(historia, escena):
    """El lugar que tiene anotado, si ya está escrita; si no, el que pide su plan."""
    suya = historia.escenas.get(escena)
    if not suya:
        return None
    return suya.lugar[0] if suya.lugar else next((piezas[1] for piezas, _ in suya.debe if piezas[0] == "en"), None)


def _no_estaban(historia, describe, anterior, presentes):
    """Quién sale ahora y no salió en la escena de antes: Hugo encontraba una carta en el desván, y en la siguiente bajaba del desván
    con ella Irene, que no había subido."""
    if anterior not in historia.escenas:
        return ""
    estaban = historia.escenas[anterior].presentes or _plan(historia, historia.escenas[anterior], describe)[0]
    faltaban = [quien for quien in presentes if quien not in estaban] if estaban else []
    if len(faltaban) > 1:
        return f", en la que no estaban {', '.join(faltaban[:-1])} y {faltaban[-1]}, que ni vienen de allí ni lo saben"
    return f", en la que no estaba {faltaban[0]}, que ni viene de allí ni lo sabe" if faltaban else ""


def _como_empieza(historia, escena):
    """Cada escena, de una manera. En un guion no: allí manda lo que se ve."""
    orden = list(historia.escenas)
    if len(orden) == 1 or historia.genero.se_representa:
        return []
    n = orden.index(escena)
    acaba = f" y acábala {ACABA[n % len(ACABA)] if n + 1 < len(orden) else CIERRA}"
    return [f"Empieza la escena {EMPIEZA[n % len(EMPIEZA)]}{acaba}."]


def _lista(titulo, cosas):
    return [titulo, *(f"- {cosa}" for cosa in cosas)] if cosas else []


def _personajes(historia, describe, gente, ahora):
    """`ahora`: [el año de la escena], si el plan lo dice. El arnés no sabe la edad de nadie hasta que la escena tiene fecha."""
    psique = {}
    for quien, tipo, que, _ in historia.psique:
        psique.setdefault(quien, []).append(f"{PSIQUE.get(tipo, tipo)} {que}")
    lineas = ["Personajes:"]
    for personaje in historia.personajes:
        dicha, nace = gente.get(personaje, {}).get("edad"), historia.personajes[personaje]
        if ahora and nace and dicha in (None, "edad desconocida"):
            dicha = f"{ahora[0] - nace[0].year} años"
        edad = "; ".join(filter(None, (dicha, _entonces(historia, personaje))))
        rasgos = "; ".join(rasgo for rasgo in (describe.get(personaje), *psique.get(personaje, [])) if rasgo)
        lineas.append(f"- {personaje}" + (f" ({edad})" if edad else "") + (f": {rasgos}" if rasgos else ""))
    return lineas


def _entonces(historia, personaje):
    """La edad que tenía cuando pasó lo de antes del libro."""
    nace = historia.personajes[personaje]
    return que_edad(nace[0].year, anos_de(*map(_fecha, historia.trasfondos.values()))) if nace else ""


def _lo_fijo(historia):
    """Lo que tiene que decirse igual en todas las escenas: cuándo pasó lo de antes, cómo es cada cosa."""
    antes = [(_fecha(suceso), suceso.titulo) for suceso in historia.trasfondos.values()]
    lineas = _lista("Lo que pasó antes del libro:", [f"{fecha}: {que}." for fecha, que in antes if fecha])
    fijos = [
        f"{de}, {que}: {es}." for verbo, de, que, es, hecho in historia.datos if verbo == "dato" and not hecho.escena
    ]
    return lineas + _lista("Lo que no cambia en todo el libro (dilo solo si viene a cuento):", fijos)


def _fecha(suceso):
    """La de un trasfondo, dicha en palabras. Si es aproximada, tal como está escrita."""
    if not suceso.cuando:
        return ""
    fecha = suceso.cuando[2].texto.partition(" ")[2].split(" ")[0]
    return fechas.en_palabras(fecha) if re.fullmatch(r"\d{4}(-\d\d){0,2}", fecha) else ""


def _hasta_ahora(historia, ghost, escena):
    """Lo que ha pasado en las anteriores, según el plan. Sin esto, un muerto de la primera escena llama por teléfono en la
    segunda: de lo que no está anotado, el modelo solo ve cómo acaba la escena de antes."""
    orden = list(historia.escenas)
    antes, lineas = orden[: orden.index(escena)], []
    for lejos, otra in zip(range(len(antes), 0, -1), antes):
        pasa = (encargo.bloque(ghost, otra).get("que_pasa") or "").strip()
        if pasa:
            lineas.append(f"- {pasa if lejos <= ENTERAS else next(iter(prosa.frases(pasa)), pasa)}")
    return ["", "Lo que ha pasado hasta ahora (no lo cuentes otra vez ni lo contradigas):", *lineas] if lineas else []


def _lo_que_no_esta(fuera, que_pasa):
    """`fuera`: {objeto: por qué}. Si la escena trata de él, prohibirlo no sirve: que se diga cómo ha llegado."""
    hacen_falta = [
        objeto for objeto, por_que in fuera.items() if por_que != objetos.ROTO and imagenes.sale_en(objeto, que_pasa)
    ]
    prohibidos = [f"{objeto}: {por_que}" for objeto, por_que in fuera.items() if objeto not in hacen_falta]
    lineas = _lista("Esto no está aquí, y no puede salir:", prohibidos)
    return lineas + _lista(
        "Esto estaba en otra parte, y aquí hace falta. Di, de pasada, cómo ha llegado:",
        [f"{objeto}: {fuera[objeto]}" for objeto in hacen_falta],
    )


def _aun_no_saben(historia, escena):
    """Al final, que es donde más caso hace: en medio de la lista de lo que hay en la escena, lo recordaba igual."""
    return [
        f"{quien} todavía no sabe esto: {'; '.join(f'«{secreto}»' for secreto in secretos)}. Lo averigua más adelante, no aquí: ni lo dice, "
        "ni lo recuerda, ni lo ha visto en ningún sitio."
        for quien, secretos in lo_que_ignoran(historia, escena).items()
    ]


def _ya_conocidas(historia, ghost, escena):
    """Los objetos que ya han salido, según el plan de las escenas de antes."""
    antes = itertools.takewhile(lambda otra: otra != escena, historia.escenas)
    ha_pasado = " ".join(encargo.bloque(ghost, otra).get("que_pasa") or "" for otra in antes)
    return [objeto for objeto in historia.objetos if imagenes.sale_en(objeto, ha_pasado)]


def _aun_sin_decir(cifras, lineas):
    """Las frases que dan una fecha o una cantidad que no está ya en lo que se le ha dicho."""
    dichas = set(re.findall(r"\d+", "\n".join(lineas)))
    return [frase for frase in cifras if set(re.findall(r"\d+", frase)) - dichas]


def _cual_es(historia, escena):
    datos, orden = historia.escenas[escena], list(historia.escenas)
    capitulo = f", del capítulo «{datos.capitulo}»" if datos.capitulo else ""
    return f"Escena {orden.index(escena) + 1} de {len(orden)}: «{datos.titulo}»{capitulo}."


def _plan(historia, datos, describe, respuestas=None):
    """(quién está, dónde pasa, lo que tiene que quedar contado), según los «debe» de la escena. `respuestas`: {pregunta: la suya}."""
    presentes, donde, cuenta = [], [], []
    for piezas, _ in datos.debe:
        if piezas[0] == "en":
            donde.append(_donde(historia, piezas[1]))
        elif piezas[0] == "presentes":
            presentes = [pieza.strip(",") for pieza in piezas[1:]]
        else:
            cuenta.append(encargo.explicar(piezas, historia, describe, respuestas))
    return presentes, donde, cuenta


def _donde(historia, lugar):
    dentro_de = historia.lugares.get(lugar)
    return f"Dónde: {lugar}" + (f" (en {dentro_de})" if dentro_de else "") + "."


def _llevan(gente):
    return [f"{persona['personaje']}: {', '.join(persona['lleva'])}" for persona in gente if persona.get("lleva")]


def _estado(estado, presentes):
    saben = [
        f"{persona['personaje']}: " + "; ".join(f"«{secreto}»" for secreto in persona["sabe"])
        for persona in presentes
        if persona.get("sabe")
    ]
    lineas = _lista("Lo que ya sabe cada uno al empezar (lo demás no lo sabe):", saben)
    lineas += _lista("Lo que lleva cada uno:", _llevan(presentes))
    lector = (estado.get("lector") or {}).get("sabe")
    if lector:
        sabido = (f"«{cosa}»" if isinstance(cosa, str) else str(cosa) for cosa in lector)
        lineas.append("El lector ya sabe: " + "; ".join(sabido))
    return lineas
