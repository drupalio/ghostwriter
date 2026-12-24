"""Los textos de los que aprende el motor de Markov y lo que se ha contado en ellos."""

from __future__ import annotations

import hashlib
import json
import zlib
from collections import Counter, defaultdict

CORTE = "\x1f"  # separa los estados de un contexto


def huella(*partes):
    return hashlib.sha256(json.dumps(partes, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def poner(almacen, corpus, textos):
    """Deja un corpus con estos textos: {nombre: (huella, etiquetas, contenido, palabras, contar)}.

    Solo se cuenta lo que ha cambiado: `contar()` da {(voz, cadena, contexto, sigue): veces}. Devuelve cuántos se han
    aprendido y cuántos se han olvidado."""
    with almacen.abrir() as con:
        filas = con.execute("SELECT id, nombre, huella FROM textos WHERE corpus = ?", (corpus,))
        habia = {fila["nombre"]: (fila["id"], fila["huella"]) for fila in filas}
        sobran = [ident for nombre, (ident, suya) in habia.items() if nombre not in textos or textos[nombre][0] != suya]
        con.executemany("DELETE FROM textos WHERE id = ?", [(ident,) for ident in sobran])
        nuevos = 0
        for nombre, (suya, etiquetas, contenido, palabras, contar) in textos.items():
            if nombre in habia and habia[nombre][1] == suya:
                continue
            nuevos += 1
            texto = con.execute(
                "INSERT INTO textos (corpus, nombre, huella, etiquetas, contenido, palabras) VALUES (?, ?, ?, ?, ?, ?)",
                (corpus, nombre, suya, _json(etiquetas), zlib.compress(contenido.encode()), palabras),
            ).lastrowid
            con.executemany(
                "INSERT INTO cuentas VALUES (?, ?, ?, ?, ?, ?)",
                [(texto, voz, cadena, CORTE.join(ctx), sigue, n) for (voz, cadena, ctx, sigue), n in contar().items()],
            )
    return nuevos, len(sobran)


def olvidar(almacen, corpus):
    with almacen.abrir() as con:
        return con.execute("DELETE FROM textos WHERE corpus = ?", (corpus,)).rowcount


def lista(almacen):
    """[{id, corpus, nombre, etiquetas, palabras, huella}], sin el contenido."""
    with almacen.abrir() as con:
        filas = con.execute("SELECT id, corpus, nombre, etiquetas, palabras, huella FROM textos ORDER BY id").fetchall()
    return [{**dict(fila), "etiquetas": json.loads(fila["etiquetas"])} for fila in filas]


def contenidos(almacen, idents):
    """{id: texto}"""
    with almacen.abrir() as con:
        filas = [con.execute("SELECT id, contenido FROM textos WHERE id = ?", (ident,)).fetchone() for ident in idents]
    return {fila["id"]: zlib.decompress(fila["contenido"]).decode() for fila in filas}


def cuentas(almacen, idents, cadena):
    """{voz: {contexto: Counter(sigue)}} de una cadena en esos textos."""
    salida = defaultdict(lambda: defaultdict(Counter))
    with almacen.abrir() as con:
        for ident in idents:
            for voz, contexto, sigue, n in con.execute(
                "SELECT voz, contexto, sigue, n FROM cuentas WHERE texto = ? AND cadena = ?", (ident, cadena)
            ):
                salida[voz][tuple(contexto.split(CORTE))][sigue] += n
    return salida


def _json(datos):
    return json.dumps(datos, ensure_ascii=False, sort_keys=True)
