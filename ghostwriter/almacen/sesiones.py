"""Las evaluaciones guardadas: cada una, con el resultado de sus etapas, para seguirla otro día o compararla."""

from __future__ import annotations

import json
import secrets
from datetime import datetime

EN_MARCHA = "running"


def crear(almacen, historia, propuesta):
    ident, ahora = secrets.token_hex(6), _ahora()
    with almacen.abrir() as con:
        con.execute(
            "INSERT INTO sesiones (id, historia, estado, creada, tocada, propuesta) VALUES (?, ?, ?, ?, ?, ?)",
            (ident, historia, EN_MARCHA, ahora, ahora, _texto(propuesta)),
        )
    return ident


def guardar_etapa(almacen, sesion, puesto, nombre, resultado, estado=EN_MARCHA):
    with almacen.abrir() as con:
        ahora = _ahora()
        con.execute(
            "INSERT OR REPLACE INTO etapas VALUES (?, ?, ?, ?, ?)", (sesion, puesto, nombre, _texto(resultado), ahora)
        )
        con.execute("UPDATE sesiones SET estado = ?, tocada = ? WHERE id = ?", (estado, ahora, sesion))


def empezar_de_nuevo(almacen, sesion):
    """Olvida las etapas hechas: la novela ha cambiado desde entonces."""
    with almacen.abrir() as con:
        con.execute("DELETE FROM etapas WHERE sesion = ?", (sesion,))


def leer(almacen, sesion):
    """La sesión con sus etapas {nombre: resultado}, en orden; None si no existe."""
    with almacen.abrir() as con:
        fila = con.execute("SELECT * FROM sesiones WHERE id = ?", (sesion,)).fetchone()
        if fila is None:
            return None
        etapas = con.execute("SELECT * FROM etapas WHERE sesion = ? ORDER BY puesto", (sesion,))
        return {**_ficha(fila), "etapas": {etapa["nombre"]: json.loads(etapa["resultado"]) for etapa in etapas}}


def lista(almacen, historia):
    """Las de una historia, de la última a la primera, sin sus etapas."""
    with almacen.abrir() as con:
        filas = con.execute("SELECT * FROM sesiones WHERE historia = ? ORDER BY tocada DESC, rowid DESC", (historia,))
        return [_ficha(fila) for fila in filas]


def decidir(almacen, sesion, decision):
    """Lo que ha decidido el escritor, que manda sobre el resultado."""
    with almacen.abrir() as con:
        con.execute("UPDATE sesiones SET decision = ?, tocada = ? WHERE id = ?", (decision, _ahora(), sesion))


def borrar(almacen, sesion):
    with almacen.abrir() as con:
        con.execute("DELETE FROM sesiones WHERE id = ?", (sesion,))


def _ficha(fila):
    return {**{campo: fila[campo] for campo in fila.keys()}, "propuesta": json.loads(fila["propuesta"])}


def _ahora():
    return datetime.now().isoformat(" ", "seconds")


def _texto(datos):
    return json.dumps(datos, ensure_ascii=False)
