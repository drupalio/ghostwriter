"""Cómo planea y escribe la IA un ensayo o un informe: solo con lo que hay en los documentos del autor."""

from __future__ import annotations

from ghostwriter.escritor.ensayo.dudas import dudar
from ghostwriter.escritor.ensayo.lectura import reunir
from ghostwriter.escritor.ensayo.marcas import a_citas, a_marcas, en_marcas, para_el_autor
from ghostwriter.escritor.ensayo.pedido import pedido
from ghostwriter.escritor.ensayo.textos import CAMBIA, ESCRIBE, PLAN, PLANEA, PULE, REESCRIBE, encargar
from ghostwriter.escritor.ensayo.traduccion import Traduccion
from ghostwriter.escritor.oficio import Oficio

ENSAYISTA = Oficio(
    esquema=PLAN,
    planea=PLANEA,
    encargar=encargar,
    traducir=Traduccion,
    escribe=ESCRIBE,
    cambia=CAMBIA,
    pule=PULE,
    reescribe=REESCRIBE,
    pedido=pedido,
    reunir=reunir,
    dudar=dudar,
    anotar=a_citas,
    mostrar=a_marcas,
    pruebas=para_el_autor,
    avisar=en_marcas,
    temperatura=0.6,
    pule_con_el_pedido=True,
)
