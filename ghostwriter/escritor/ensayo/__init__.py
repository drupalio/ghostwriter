"""Cómo planea y escribe la IA un ensayo o un informe: solo con lo que hay en los documentos del autor. Un ensayo defiende
una tesis; un informe cuenta lo que hay."""

from __future__ import annotations

from dataclasses import replace

from ghostwriter.escritor.adversario.del_plan import discutir
from ghostwriter.escritor.ensayo.dudas import dudar
from ghostwriter.escritor.ensayo.lectura import reunir
from ghostwriter.escritor.ensayo.marcas import a_citas, a_marcas, con_otras_pruebas, en_marcas, para_el_autor
from ghostwriter.escritor.ensayo.pedido import pedido
from ghostwriter.escritor.ensayo.textos import (
    CONSERVA,
    ESCRIBE,
    ESCRIBE_UN_INFORME,
    PLAN,
    PLAN_DE_INFORME,
    PLANEA,
    PLANEA_UN_INFORME,
    encargar,
)
from ghostwriter.escritor.ensayo.traduccion import Traduccion
from ghostwriter.escritor.oficio import Oficio

ENSAYISTA = Oficio(
    esquema=PLAN,
    planea=PLANEA,
    encargar=encargar,
    traducir=Traduccion,
    escribe=ESCRIBE,
    conserva=CONSERVA,
    pedido=pedido,
    reunir=reunir,
    dudar=dudar,
    discutir=discutir,
    anotar=a_citas,
    mostrar=a_marcas,
    pruebas=para_el_autor,
    con_otras_pruebas=con_otras_pruebas,
    avisar=en_marcas,
    temperatura=0.6,
    pule_con_el_pedido=True,
)
INFORMADOR = replace(
    ENSAYISTA, esquema=PLAN_DE_INFORME, planea=PLANEA_UN_INFORME, escribe=ESCRIBE_UN_INFORME, discutir=None
)
