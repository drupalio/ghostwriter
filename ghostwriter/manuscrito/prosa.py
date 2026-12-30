"""La prosa que lee el lector: sin anotaciones, partida en narración, diálogo y frases."""

from __future__ import annotations

import re

from ghostwriter.manuscrito import anotaciones, partes

PALABRA = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+")
FIN = r"(?<=[.?!…])\s+(?=[—«“A-ZÁÉÍÓÚÑ¿¡])"
ENTRE_FRASES = re.compile(rf"{FIN}|—[.,;:]?")  # al leer solo al narrador, también las rayas


def prosa(texto):
    """Lo que lee el lector, sin títulos ni separadores."""
    t = anotaciones.limpiar(texto)
    t = re.sub(r"^\s*(#.*|\*\s*\*\s*\*|\*\*[^*\s]+\.\*\*)\s*$", "", t, flags=re.M)
    return re.sub(r"\*\*[^*\s]+\.\*\*\s*", "", t)


def sin_listas(texto):
    """Lo que va de corrido: en unos ingredientes o en unos pasos se repiten las cosas, y no es un descuido."""
    return "\n".join(linea for linea in texto.split("\n") if not partes.LISTA.match(linea))


def con_cifras(textos, tope=10):
    """Las últimas frases que dan una fecha o una cantidad nueva: lo que no puede cambiar de una escena a otra."""
    dadas, salida = set(), []
    for frase in (frase for texto in textos for frase in frases(prosa(texto))):
        suyas = set(re.findall(r"\d+", frase))
        if suyas - dadas:
            salida.append(frase)
        dadas |= suyas
    return salida[-tope:]


def narracion(texto):
    """El texto con lo que dicen los personajes en blanco (mismo largo, para que las posiciones sigan valiendo): las
    réplicas tras la raya y lo que va entre comillas. Quedan los incisos del narrador («—dijo Marcos—»)."""
    partes = []
    for linea in texto.split("\n"):
        if linea.lstrip().startswith("—"):
            trozos = linea.split("—")
            linea = "—".join(" " * len(x) if k % 2 else x for k, x in enumerate(trozos))
        partes.append(re.sub(r"«[^»]*»|“[^”]*”", lambda m: " " * len(m[0]), linea))
    return "\n".join(partes)


def lo_que_se_dice(texto):
    """Al revés: solo lo que dicen los personajes o va entre comillas, con lo demás en blanco."""
    return "".join(" " if letra == narrada != "\n" else letra for letra, narrada in zip(texto, narracion(texto)))


def lo_que_narra(texto):
    """[(la frase tal como está en el texto, lo que dice en ella el narrador)]. Si en medio habla alguien, a trozos: así la frase se
    encuentra luego en el texto."""
    leido, salida = prosa(texto), []
    for linea, narrada in zip(leido.split("\n"), narracion(leido).split("\n")):
        cortes = [(m.start(), m.end()) for m in ENTRE_FRASES.finditer(narrada)]
        empiezan, acaban = [0, *(hasta for _, hasta in cortes)], [*(desde for desde, _ in cortes), len(linea)]
        for desde, hasta in zip(empiezan, acaban):
            if PALABRA.search(narrada[desde:hasta]):
                salida.append((linea[desde:hasta].strip(), " ".join(narrada[desde:hasta].split())))
    return salida


def frases(texto):
    """Frases, partiendo por . ? ! … aunque vayan dentro de un diálogo."""
    trozos = re.split(FIN, " ".join(texto.split()))
    return [f for f in trozos if PALABRA.search(f)]
