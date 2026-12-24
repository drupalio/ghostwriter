"""Mirar lo escrito: qué se repite, cuánto se sale un fragmento de un perfil y en qué se diferencian dos obras.

Nada de esto es un fallo: una frase rara puede ser la mejor de la página."""

from __future__ import annotations

import math
from collections import Counter

from ghostwriter.markov import discurso, fichas, gramatica, patrones, perfil
from ghostwriter.markov.cadena import FIN, sin_haber_leido
from ghostwriter.markov.corpus import Seleccion

NIVELES = {"lexica": "lexical", "sintactica": "syntactic", "discursiva": "discursive"}
MUESTRA = 40  # secuencias del modelo con las que se compara
SORPRENDE = 3  # bits por encima de lo suyo
TODO = Seleccion()


def _frases(encargo, cuales):
    """Las frases de los textos más concretos que se han pedido."""
    return [frase for _, texto in encargo.corpus.fichas(cuales[-1]) for parrafo in texto for frase in parrafo]


def _del_texto(encargo):
    return fichas.de_texto(encargo.texto, encargo.propios())


# 4. Secuencias que más se repiten


def secuencias(encargo, _cadenas):
    cual = encargo.modelos[-1]
    textos = encargo.corpus.textos(cual)
    de_hechos = [(t["etiquetas"].get("escena") or t["nombre"], t["etiquetas"].get("hechos") or []) for t in textos]
    de_formas = [(_sitio(texto), discurso.de_texto(escrito)) for texto, escrito in encargo.corpus.fichas(cual)]
    salen = []
    for unas, modelo in ((de_hechos, "semantic"), (de_formas, "discursive")):
        for uno in patrones.frecuentes(unas)[: encargo.cuantos]:
            salen.append({**uno, "text": " → ".join(uno["pattern"]), "model": modelo})
    return {"patterns": salen}


def _sitio(texto):
    return texto["etiquetas"].get("escena") or f"{texto['corpus']} {texto['nombre']}"


# 8. Cuánto se espera una estructura


def probabilidad(encargo, cadenas):
    """Los bits de cada paso en la cadena sintáctica y en la discursiva, junto a los que gasta normalmente el modelo."""
    escrito = _del_texto(encargo)
    if not escrito:
        return {"reason": "no hay texto que mirar"}
    suyas = {
        "sintactica": [gramatica.etiquetar(frase) for parrafo in escrito for frase in parrafo],
        "discursiva": [discurso.de_texto(escrito)],
    }
    del_modelo, de_todo = (
        {
            "sintactica": [gramatica.etiquetar(f) for _, texto in leido for parrafo in texto for f in parrafo],
            "discursiva": [discurso.de_texto(texto) for _, texto in leido],
        }
        for leido in (encargo.corpus.fichas(encargo.modelos[-1]), encargo.corpus.fichas(TODO))
    )
    return {
        "readings": [
            _lectura(cadenas[nivel], nivel, suyas[nivel], del_modelo[nivel], de_todo[nivel]) for nivel in suyas
        ]
    }


def _lectura(cadena, nivel, suyas, del_modelo, de_todo):
    """`de_todo`: lo mismo de todos los textos leídos, para no contar el fragmento si es uno de ellos."""
    quedan, ya_leidas = Counter(map(tuple, de_todo)), []
    for secuencia in map(tuple, suyas):
        if quedan[secuencia]:
            quedan[secuencia] -= 1
            ya_leidas.append(secuencia)
    with sin_haber_leido(cadena, ya_leidas):
        bits = [par for secuencia in suyas for par in _con_lo_de_antes(cadena, secuencia)]
    media = sum(b for _, _, b in bits) / len(bits)
    normal = _lo_normal(cadena, del_modelo)
    if normal is None:
        nota = "no hay bastante escrito para saber si es habitual"
    elif media > normal + 1:
        nota = "se espera menos de lo normal en estos textos; no quiere decir que esté mal"
    else:
        nota = "dentro de lo habitual en estos textos"
    raras = sorted(bits, key=lambda uno: -uno[2])[:4]
    return {
        "model": NIVELES[nivel],
        "bits_per_state": round(media, 2),
        "usual_bits": normal and round(normal, 2),
        "note": nota,
        "surprises": [
            {"what": _final(que), "after": tras, "bits": round(b, 1)} for que, tras, b in raras if b > media + SORPRENDE
        ],
    }


def _con_lo_de_antes(cadena, secuencia):
    for i, (estado, bits) in enumerate(cadena.bits(secuencia)):
        yield estado, " ".join(secuencia[max(0, i - 3) : i]) or "el principio", bits


def _final(estado):
    return "el final" if estado == FIN else estado


def _lo_normal(cadena, secuencias):
    """La media de bits de los textos del propio modelo, cada uno medido como si no se hubiera leído."""
    secuencias = [secuencia for secuencia in secuencias if secuencia]
    if len(secuencias) < 5:
        return None
    muestra = secuencias[:: max(1, len(secuencias) // MUESTRA)][:MUESTRA]
    todos = []
    for secuencia in muestra:
        with sin_haber_leido(cadena, [secuencia]):
            todos += [bits for _, bits in cadena.bits(secuencia)]
    return sum(todos) / len(todos)


# 9. Lo que se repite


def repeticiones(encargo, _cadenas):
    cual = encargo.modelos[-1]
    leido = encargo.corpus.fichas(cual)
    palabras = [(_sitio(t), [f.lower() for f in frase]) for t, texto in leido for p in texto for frase in p]
    dichas = [(sitio, [ficha for ficha in frase if ficha[0].isalnum()]) for sitio, frase in palabras]
    clases = [(sitio, gramatica.etiquetar(frase)) for sitio, frase in palabras]
    formas = [(_sitio(texto), discurso.de_texto(escrito)) for texto, escrito in leido]
    salen = []
    for unas, modelo, largos, veces, sirve in (
        (dichas, "lexical", (7, 6, 5, 4), 3, _con_sustancia),
        (clases, "syntactic", (9, 8, 7), 4, lambda patron: patron[0].isalpha() and patron[-1].isalpha()),
        (formas, "discursive", (8, 7, 6, 5), 3, lambda patron: len(set(patron)) > 2),
    ):
        for uno in patrones.repetidos(unas, veces, largos, sirve)[: encargo.cuantos]:
            texto = _ejemplo(uno["pattern"], palabras) if modelo == "syntactic" else " ".join(uno["pattern"])
            salen.append({**uno, "text": texto, "model": modelo})
    return {"patterns": salen}


def _ejemplo(clases, palabras):
    """Una frase del texto con esa construcción: dice más que «PREP ART NOM»."""
    for _, frase in palabras:
        suyas = gramatica.etiquetar(frase)
        for i in range(len(suyas) - len(clases) + 1):
            if suyas[i : i + len(clases)] == clases:
                return fichas.unir(frase[i : i + len(clases)], empieza=False)
    return " ".join(clases)


def _con_sustancia(patron):
    """«la puerta de la torre» sí; «de la que se» no."""
    return sum(clase in ("NOM", "PART", "GER", "VPAS", "VIMP") for clase in gramatica.etiquetar(list(patron))) >= 2


# 5, 6 y 10. Comparar


def comparar(encargo, _cadenas):
    """Dos estilos, rasgo a rasgo."""
    if not encargo.contra:
        return {"reason": "falta con quién comparar"}
    uno, otro = _frases(encargo, encargo.modelos), _frases(encargo, encargo.contra)
    if min(map(perfil.palabras, (uno, otro))) < perfil.MINIMO:
        return {"reason": "uno de los dos tiene muy poco texto"}
    a, b = perfil.medir(uno), perfil.medir(otro)
    return {"distance": round(perfil.distancia(a, b), 4), "differences": perfil.diferencias(a, b, encargo.cuantos + 5)}


def contra_corpus(encargo, cadenas):
    """Como comparar dos estilos, y además qué palabras usa la obra mucho más, o mucho menos, que los otros textos."""
    salida = comparar(encargo, cadenas)
    if "reason" not in salida:
        uno, otro = (Counter(_contenido(_frases(encargo, cuales))) for cuales in (encargo.modelos, encargo.contra))
        salida["differences"] += _palabras_propias(uno, otro, encargo.cuantos + 5)
    return salida


def _contenido(frases):
    for frase in frases:
        for ficha, clase in zip(frase, gramatica.etiquetar(frase)):
            if clase in ("NOM", "VPAS", "VIMP", "PART", "GER"):
                yield ficha.lower()


def _palabras_propias(uno, otro, cuantas):
    """Las que más se separan de lo esperado (razón de verosimilitud)."""
    n, m = sum(uno.values()) or 1, sum(otro.values()) or 1

    def separa(palabra):
        a, b = uno[palabra], otro[palabra]
        esperadas = (n * (a + b) / (n + m), m * (a + b) / (n + m))
        return 2 * sum(x * math.log(x / e) for x, e in zip((a, b), esperadas) if x)

    todas = [palabra for palabra in uno.keys() | otro.keys() if uno[palabra] + otro[palabra] >= 3]
    todas.sort(key=lambda palabra: (-separa(palabra), palabra))
    return [
        {"trait": "el vocabulario", "what": p, "in_a": round(uno[p] / n, 5), "in_b": round(otro[p] / m, 5)}
        for p in todas[:cuantas]
    ]


def desviacion(encargo, cadenas):
    """Cuánto se sale un fragmento de como escribe el modelo, y en qué."""
    suyas = [frase for parrafo in _del_texto(encargo) for frase in parrafo]
    ya = set(map(tuple, suyas))
    todas = _frases(encargo, encargo.modelos)
    frases = [frase for frase in todas if tuple(frase) not in ya]  # si el fragmento es suyo, sin contarlo
    donde = perfil.cuanto_se_sale(suyas, frases, encargo.semilla)
    if donde is None:
        return {"reason": f"hacen falta {perfil.MINIMO} palabras, y cuatro veces más del modelo"}
    leidas = _frases(encargo, [TODO])
    clases = lambda unas: [gramatica.etiquetar(frase) for frase in unas]
    return {
        "distance": donde["distance"],
        "usual_distance": donde["usual"],
        "percentile": donde["percentile"],
        "differences": perfil.diferencias(perfil.medir(suyas), perfil.medir(frases), encargo.cuantos),
        "readings": [
            _lectura(cadenas["lexica"], "lexica", suyas, todas, leidas),
            _lectura(cadenas["sintactica"], "sintactica", clases(suyas), clases(todas), clases(leidas)),
        ],
    }
