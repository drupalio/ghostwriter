"""Abre la base de datos y pone sus tablas al día."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

# Cada cambio de las tablas es una entrada más: nunca se toca una que ya ha salido.
MIGRACIONES = (
    """
    CREATE TABLE elementos (                 -- el grafo narrativo, tal como quedó la última vez
        historia TEXT NOT NULL, id TEXT NOT NULL, clase TEXT NOT NULL, datos TEXT NOT NULL,
        PRIMARY KEY (historia, id)) WITHOUT ROWID;
    CREATE TABLE cambios (                   -- el historial de cada nodo y cada relación
        n INTEGER PRIMARY KEY, historia TEXT NOT NULL, id TEXT NOT NULL, cuando TEXT NOT NULL,
        que TEXT NOT NULL, antes TEXT, despues TEXT);
    CREATE INDEX cambios_de ON cambios (historia, id);

    CREATE TABLE textos (                    -- de qué se ha aprendido: cada escena, o cada trozo de un libro
        id INTEGER PRIMARY KEY, corpus TEXT NOT NULL, nombre TEXT NOT NULL, huella TEXT NOT NULL,
        etiquetas TEXT NOT NULL, contenido BLOB NOT NULL, palabras INTEGER NOT NULL, UNIQUE (corpus, nombre));
    CREATE TABLE cuentas (                   -- cuántas veces siguió esto a aquello, en cada texto y en cada voz
        texto INTEGER NOT NULL REFERENCES textos ON DELETE CASCADE, voz TEXT NOT NULL, cadena TEXT NOT NULL,
        contexto TEXT NOT NULL, sigue TEXT NOT NULL, n INTEGER NOT NULL,
        PRIMARY KEY (texto, voz, cadena, contexto, sigue)) WITHOUT ROWID;

    CREATE TABLE sesiones (                  -- cada evaluación, y por qué etapa va
        id TEXT PRIMARY KEY, historia TEXT NOT NULL, estado TEXT NOT NULL, creada TEXT NOT NULL,
        tocada TEXT NOT NULL, propuesta TEXT NOT NULL, decision TEXT);
    CREATE TABLE etapas (
        sesion TEXT NOT NULL REFERENCES sesiones ON DELETE CASCADE, puesto INTEGER NOT NULL, nombre TEXT NOT NULL,
        resultado TEXT NOT NULL, cuando TEXT NOT NULL, PRIMARY KEY (sesion, nombre));
    """,
)


class Almacen:
    """La base de datos de una carpeta de historias."""

    def __init__(self, carpeta):
        self.ruta = Path(carpeta) / ".ghostwriter" / "motores.sqlite"

    @contextmanager
    def abrir(self):
        """Una conexión para una operación: o se guarda entera, o nada."""
        self.ruta.parent.mkdir(exist_ok=True)
        con = sqlite3.connect(self.ruta, timeout=20)
        try:
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys = ON")
            _poner_al_dia(con)
            with con:
                yield con
        finally:
            con.close()


def _poner_al_dia(con):
    hecho = con.execute("PRAGMA user_version").fetchone()[0]
    for n, cambio in enumerate(MIGRACIONES[hecho:], hecho + 1):
        con.executescript(f"BEGIN; {cambio} PRAGMA user_version = {n}; COMMIT;")
