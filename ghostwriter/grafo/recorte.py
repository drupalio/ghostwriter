"""Quita de una vista lo que está oculto y lo que queda fuera del periodo."""

from __future__ import annotations

from ghostwriter.grafo import tiempo


def limitar(grafo, nodos, aristas, filtro):
    """Quita lo oculto y lo que queda fuera del periodo; las aristas iguales entre dos nodos van juntas."""

    def visible(ident):
        x = grafo.nodos.get(ident)
        if x is None:
            return True  # las capas del grafo de capas
        if x["tipo"] in filtro.ocultar:
            return False
        if x["tipo"] in ("escena", "trasfondo") and not tiempo.en_periodo(grafo, x["clave"], filtro):
            return False
        return True

    vistas = {}
    for a in aristas:
        if a["capa"] in filtro.ocultar or not tiempo.en_periodo(grafo, a.get("escena"), filtro):
            continue
        if not (visible(a["de"]) and visible(a["a"])):
            continue
        k = (a["de"], a["a"], a["tipo"])
        if k in vistas:
            vistas[k]["veces"] = vistas[k].get("veces", 1) + 1
            vistas[k].setdefault("escenas", [vistas[k].get("escena")]).append(a.get("escena"))
        else:
            vistas[k] = dict(a)
    lista = list(vistas.values())
    usados = {a["de"] for a in lista} | {a["a"] for a in lista}
    ns = [n for n in nodos if visible(n["id"]) and (n.get("foco") or n["id"] in usados or not lista)]
    return {
        "nodos": ns,
        "aristas": [a for a in lista if a["de"] in {n["id"] for n in ns} and a["a"] in {n["id"] for n in ns}],
    }
