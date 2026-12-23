"""Los datos y las propiedades de personajes, lugares y objetos."""

from __future__ import annotations

import difflib
import re

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.vocabulario import DOMINIOS


def leer_dato(historia, escena, verbo, a, hecho):
    """Lo que no cambia solo: el color de los ojos, un nombre, qué timón lleva el barco."""
    porque = len(a) == 5 and verbo == "cambia" and a[3] == "porque"
    sintaxis.exigir(
        len(a) == 3 or porque,
        f'{verbo} PERSONAJE|LUGAR|OBJETO "ojos" "negros"' + (' [porque "motivo"]' if verbo == "cambia" else ""),
    )
    sintaxis.exigir(verbo == "dato" or escena, "«cambia» dentro de una escena")
    sintaxis.conocido(
        a[0], {**historia.personajes, **historia.lugares, **historia.objetos}, "personaje, lugar u objeto"
    )
    historia.datos.append((verbo, a[0], a[1], a[2], hecho))


def valor_de(historia, tipo, valor):
    """Comprueba que el valor es de su tipo y lo deja escrito siempre igual."""
    if tipo == "Número":
        sintaxis.exigir(re.fullmatch(r"-?\d+([.,]\d+)?", valor), f"un número, no «{valor}»")
        n = float(valor.replace(",", "."))
        return str(int(n)) if n == int(n) else str(n)
    if tipo in DOMINIOS:
        return sintaxis.conocido(valor, getattr(historia, DOMINIOS[tipo]), tipo.lower())
    if valor not in historia.tipos[tipo]:
        parecido = difflib.get_close_matches(valor, historia.tipos[tipo], 1)
        raise ErrorGhost(
            f"«{valor}» no es {tipo}: {' | '.join(historia.tipos[tipo])}"
            + (f"; ¿querías decir {parecido[0]}?" if parecido else "")
        )
    return valor


def leer_propiedad(historia, escena, prop, a, hecho, cambio=False):
    """ojos Elena castaño · cambia ojos Elena verde porque "lentillas". Una «propiedad» no cambia sola: dos valores
    distintos piden un «cambia» entre medias. Un «estado» cambia cuando la historia lo diga."""
    dominio, tipo, cambia_sola, _ = historia.propiedades[prop]
    a, porque = sintaxis.separar_porque(a)
    a = [x for x in a if x != "="]
    forma = f"{'cambia ' if cambio else ''}{prop} {dominio.upper()} {tipo.upper()}" + (
        ' [porque "motivo"]' if cambio else ""
    )
    sintaxis.exigir(len(a) == 2 and (cambio or not porque), forma)
    sintaxis.exigir(not cambio or escena, "«cambia» dentro de una escena")
    sujeto = sintaxis.conocido(a[0], getattr(historia, DOMINIOS[dominio]), dominio.lower())
    valor = valor_de(historia, tipo, a[1])
    historia.valores.append((prop, sujeto, valor, porque, cambio, hecho))
    if not cambia_sola:  # lo comprueba lo mismo que los «dato»
        historia.datos.append(("cambia" if cambio else "dato", sujeto, prop, valor, hecho))
