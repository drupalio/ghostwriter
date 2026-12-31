"""Mide si el modelo corrige los nombres mal escritos y deja los raros: python -m pruebas.medir_nombres [modelo].
Necesita Ollama abierto.

No es una prueba automática: pásalo antes y después de tocar `ESCRIBE` o `SUENA`, en `escritor/novela/nombres_propios.py`.
"""

from __future__ import annotations

import sys

from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.novela.nombres_propios import como_se_escribe
from ghostwriter.ia import ollama

BIEN = """Eustaquio Wenceslao Gumersindo Remedios Ruperta Kevin Katia Yolanda Joaquín Ximena Iker Eneko Aitana Nkechi Aiko Dimitri
Svetlana Ofelia Candelaria Hermenegildo Baldomero Críspulo Olalla Nuño Xoán Pau Jordi Clara Tomás Mateo Julián Zoraida Yamileth Brayan
Quetzalli Itzel Fermín Leocadia Evaristo Casilda Elvira Damián Saturnino Teodora Ulises Zacarías Íñigo Abril Vera Bruno Ibáñez Quiroga
Echeverría Montoya Zúñiga Olmedo Valcárcel Ferrer Bustamante Aguirre Ruiz Ortuño Baeza Llorente Etxebarria Villaseñor Ochoa Kaelen Thalindra
Orvek Aldara Morwen Zaruk"""
MAL = """Eustakio Gumercindo Joaquin Tomas Ines Julian Hermenejildo Elbira Balentina Rremedios Vruno Sesilia Garsía Martines Echeberria
Valcarsel Casimiroo Evaristto Fermin Ygnacio Aurelioo Eluterio Zakarías Teodhora"""


def medir(que, nombres, modelo, acierta):
    bien = 0
    for nombre in nombres.split():
        es = como_se_escribe(nombre, modelo)
        bien += acierta(es != nombre)
        if es != nombre or not acierta(False):
            print(f"{'  ' if acierta(es != nombre) else '✗ '}{nombre} → {es}", flush=True)
    print(f"→ {que}: {bien} de {len(nombres.split())}\n")


if __name__ == "__main__":
    quien = Modelo(sys.argv[1] if len(sys.argv) > 1 else ollama.el_que_sabe() or ollama.MODELO)
    medir("mal escritos que corrige", MAL, quien, bool)
    medir("bien escritos que deja", BIEN, quien, lambda cambia: not cambia)
