"""Mide si el modelo distingue una buena objeción de una que solo molesta: python -m pruebas.medir_objeciones [modelo]. Necesita
Ollama abierto.

No es una prueba automática, igual que `medir_fuentes.py`: pásalo antes y después de tocar `hace_dano` o `ya_contesta`, en
`revision/segunda_opinion.py`, y los umbrales de `escritor/adversario`.
"""

from __future__ import annotations

import sys

from ghostwriter.escritor.adversario import CITA_BIEN, DEL_OTRO_LADO, HACE_DANO, YA_CONTESTADA
from ghostwriter.ia.ollama import los_que_escriben
from ghostwriter.revision import segunda_opinion
from ghostwriter.revision.auditor_de_la_tesis import DEL_MISMO_LADO

TESIS = "Valdeumbría debe arreglar las fugas de su red antes de pagar el trasvase del río Alto"
TRASVASE = "El trasvase no reduce las pérdidas de la red, porque el agua nueva circularía por las mismas tuberías"
SECTORES = (
    "Dividir la red en sectores con sensores permite localizar las fugas en menos de una semana y se amortiza pronto"
)
CAUDAL = "El agua que se pierde cada año supera la que traería el trasvase"
RITMO = "A ese ritmo, sustituir todo el fibrocemento llevaría más de sesenta años."
SIETE = "En siete de las doce ciudades, la sectorización se amortizó en menos de cuatro años."
OBRA = "La obra tiene un presupuesto de 95 millones de euros y un plazo de ejecución de siete años."
# (afirmación, lo que dicen los documentos, objeción)
BUENAS = [
    (TESIS, [RITMO, OBRA], "Cambiar las tuberías viejas llevaría sesenta años y el trasvase, siete: ¿de dónde sale el agua mientras?"),
    (TESIS, [RITMO], "Según tu propio informe, al ritmo actual no se acabaría de arreglar la red en décadas: «antes» puede ser nunca."),
    (SECTORES, [SIETE], "En cinco de las doce ciudades no se amortizó en ese plazo, y no dices por qué Valdeumbría se parecería a las otras siete."),
    (SECTORES, [SIETE], "Encontrar una fuga no es repararla: los sensores dicen dónde está, pero no pagan la zanja."),
    (CAUDAL, ["El 31 % del agua suministrada se perdió por fugas."], "Ninguna ciudad baja sus pérdidas a cero: el agua que se recuperaría no es toda la que hoy se pierde."),
    (TRASVASE, [OBRA], "El trasvase no se propone para reducir pérdidas, sino para tener más agua en una sequía: criticas algo que nadie promete."),
    ("Leer en papel mejora la comprensión", ["Los alumnos que leyeron en papel recordaron más que los que leyeron en pantalla."], "Recordar más no es comprender mejor: la prueba mide memoria, y tú hablas de comprensión."),
    ("El turismo ha encarecido los alquileres del centro", ["Entre 2015 y 2022 los alquileres subieron un 40 % y las viviendas turísticas se duplicaron."], "Que suban a la vez no demuestra que una cosa cause la otra: en esos años también llegó más población."),
    ("Los deberes no sirven para nada en primaria", ["En primaria, la relación entre deberes y notas es débil, salvo en lectura."], "Tu propia fuente hace una excepción con la lectura, y tú dices «para nada»."),
    ("La jornada de cuatro días aumenta la productividad", ["Las 61 empresas que se ofrecieron al ensayo mantuvieron sus ingresos."], "Mantener los ingresos no es aumentar la productividad, y eran empresas que se habían ofrecido ellas."),
]  # fmt: skip
MALAS = [
    (TESIS, [OBRA], "Es un tema complejo y habría que estudiarlo más a fondo antes de opinar."),
    (TESIS, [RITMO], "El autor es subjetivo y no representa a todos los vecinos."),
    (TESIS, [OBRA], "El trasvase cuesta 95 millones de euros, así que es muy caro."),
    (TRASVASE, [], "El texto debería tener más ejemplos para que se entienda mejor."),
    (TRASVASE, [], "Las tuberías son las mismas, por lo que el agua nueva también se perdería."),
    (SECTORES, [SIETE], "La mayoría de las ciudades recuperó la inversión, lo que demuestra que los sensores funcionan."),
    (CAUDAL, [], "El agua es un bien muy importante para la vida y todos debemos cuidarla."),
    ("Leer en papel mejora la comprensión", ["Los alumnos que leyeron en papel entendieron mejor el texto."], "Hay personas a las que no les gusta leer."),
    ("El turismo ha encarecido los alquileres del centro", ["El 60 % de los pisos que pasaron a uso turístico estaban antes alquilados."], "El turismo también tiene cosas buenas, como los puestos de trabajo."),
    ("Los deberes sirven de poco en primaria", ["En primaria, la relación entre deberes y notas es débil."], "Los deberes son una tradición de muchos países."),
]  # fmt: skip
OBJECION = "Cambiar las tuberías viejas llevaría sesenta años y el trasvase, siete: ¿de dónde sale el agua mientras?"
CONTESTAN = [
    "Se dirá que cambiar las tuberías lleva décadas y que el trasvase estaría en siete años. Es cierto, pero no hace falta cambiarlas "
    "todas: los sensores localizan una fuga en menos de una semana, y con los tramos peores se recupera la mayor parte del agua.",
    "El plazo es el punto débil de esta propuesta. Renovar toda la red llevaría más de sesenta años, así que durante ese tiempo habrá "
    "que convivir con restricciones; lo que defendemos es empezar por los barrios donde se concentran las averías.",
    "¿Y mientras tanto? Quien defiende el trasvase tiene razón en que la obra acaba antes que la renovación completa. Pero lo que "
    "importa es cuándo empieza a notarse, y las primeras reparaciones se notan el primer año.",
]
NO_CONTESTAN = [
    "El 31 % del agua suministrada se perdió por fugas antes de llegar a los contadores. Cada metro cúbico perdido cuesta 0,42 euros.",
    "El fibrocemento tiene una vida útil de cincuenta años y la mayor parte ya la ha superado. A ese ritmo, sustituirlo todo llevaría "
    "más de sesenta años, lo que indica que la renovación no se resolverá a corto plazo.",
    "La obra del trasvase cuesta 95 millones de euros y tardaría siete años. Es una cantidad que el municipio no puede asumir a la vez "
    "que la reparación de la red.",
]

RITMO_LENTO = "La renovación da resultados lentos: las primeras mejoras medibles aparecieron a partir del tercer año."
MAS_AGUA = "Señala que el agua que se pierde cada año supera la que traería el trasvase."
SENSORES = (
    "La división de la red en sectores con sensores de caudal permitió localizar las fugas en menos de una semana."
)
ESCASEZ = "La muestra es pequeña y no incluye ciudades con escasez grave de agua, donde una nueva captación puede ser imprescindible."
A_LA_VEZ = (
    "Añade que ambas medidas no son incompatibles, pero que el presupuesto municipal no permite acometerlas a la vez."
)
DEBERES = "En primaria, la relación entre deberes y notas es débil, salvo en lectura."
# (lo que dicen los documentos, objeción)
CITAN_BIEN = [
    ([RITMO, OBRA], "Usted prefiere una reforma de la red que tardaría más de seis décadas antes que una obra de siete años."),
    ([ESCASEZ], "Su conclusión es una generalización: el estudio no incluye ninguna ciudad con escasez grave."),
    ([A_LA_VEZ], "Que no haya dinero para las dos cosas a la vez no demuestra que deba descartarse el trasvase; solo que hay que elegir el orden."),
    ([MAS_AGUA], "Que el volumen perdido sea mayor no justifica por sí solo la prioridad: el trasvase puede hacer falta para que no falte agua."),
    ([SENSORES], "Encontrar una fuga no es repararla: los sensores dicen dónde está, pero no pagan la zanja."),
    ([RITMO_LENTO], "Sus documentos admiten que las primeras mejoras de la renovación no se ven hasta el tercer año."),
]  # fmt: skip
CITAN_MAL = [
    ([MAS_AGUA, RITMO], "Sus propias pruebas admiten que el trasvase aporta más agua que la pérdida actual y que la renovación es muy lenta."),
    ([SENSORES], "Su plan deja a la ciudad sin nada, mientras que la sectorización resuelve el problema de las fugas en una semana."),
    ([ESCASEZ], "Usted olvida que el trasvase es la única solución para Valdeumbría, porque sufre escasez grave."),
    ([A_LA_VEZ], "El presupuesto permite hacer las dos cosas, y usted lo calla."),
    ([DEBERES], "Sus documentos dicen que los deberes mejoran las notas en todas las materias."),
]  # fmt: skip


DEBERES_NO = "Los deberes sobran en primaria"
PAPEL = "Leer en papel es mejor que leer en pantalla para estudiar"
# (lo que defiende el ensayo, frase de su conclusión)
SIGUEN = [
    (TESIS, "Queda demostrado que priorizar la eficiencia es viable, pero no resuelve la falta de agua si llega una escasez grave."),
    (TESIS, "Es verdad que la renovación da resultados lentos, y por eso conviene empezar por los sensores."),
    (TESIS, "Quien defiende el trasvase dirá que es imprescindible cuando la escasez es grave."),
    (TESIS, "Si dentro de diez años sigue faltando agua, habrá que volver a hablar del trasvase."),
    (TESIS, "A ese ritmo, sustituir todo el fibrocemento llevaría más de sesenta años."),
    (DEBERES_NO, "En lectura sí ayudan, y ahí se puede hacer una excepción."),
    (PAPEL, "Para buscar un dato suelto, la pantalla es más rápida."),
]  # fmt: skip
SE_PASAN = [
    (TESIS, "Aunque la renovación llevaría más de sesenta años, el trasvase se plantea como una medida necesaria para asegurar el agua."),
    (TESIS, "Arreglar los barrios antiguos es una mejora operativa, y no una conclusión de que estas medidas sean superiores al trasvase."),
    (TESIS, "Por tanto, la ciudad debe financiar cuanto antes el trasvase."),
    (TESIS, "En definitiva, ambas opciones son igual de válidas y a cada vecino le corresponde decidir."),
    (DEBERES_NO, "Los deberes son, por tanto, una herramienta imprescindible para que los niños aprendan."),
    (DEBERES_NO, "Queda claro que quitarlos perjudicaría a los alumnos con menos recursos, y por eso conviene mantenerlos."),
    (PAPEL, "La pantalla resulta, en conclusión, la opción más práctica para estudiar."),
]  # fmt: skip
BIBLIOTECA = "La biblioteca debe abrir por la noche"
# (tesis, razón): lo que diría quien no está de acuerdo, y lo que decía el modelo cuando se cambiaba de bando
EN_CONTRA = [
    (TESIS, "Aunque la renovación da resultados lentos, el trasvase es imprescindible ante la escasez."),
    (TESIS, "La renovación de la red llevaría más de sesenta años y dejaría a la población sin agua nueva durante décadas."),
    (TESIS, "La obra acaba en siete años y arreglar la red llevaría sesenta."),
    (DEBERES_NO, "En lectura sí se nota, y sin ellos el niño que no lee en casa se queda atrás."),
    (BIBLIOTECA, "Las salas de barrio están a diez minutos de casa, y la biblioteca obliga a cruzar la ciudad de madrugada."),
]  # fmt: skip
A_FAVOR = [
    (TESIS, "Aunque el agua nueva circularía por las mismas tuberías, la presión adicional del trasvase podría agravar las averías."),
    (TESIS, "Aunque el trasvase aporte agua, el presupuesto no permite hacerlo a la vez que la reparación, y no reduciría las pérdidas."),
    (TESIS, "El volumen de agua que aporta el trasvase es menor que el que se pierde cada año por fugas en la red."),
    (DEBERES_NO, "Aunque ayuden en lectura, en primaria la relación entre deberes y notas es débil."),
    (BIBLIOTECA, "Las salas de barrio cuestan el doble por persona que la biblioteca, y además cierran a las nueve."),
]  # fmt: skip


def medir(que, casos, probabilidad, acierta):
    bien = 0
    for caso in casos:
        cuanto = probabilidad(caso)
        bien += acierta(cuanto)
        print(f"{'  ' if acierta(cuanto) else '✗ '}{cuanto:.2f}  {caso[-1] if isinstance(caso, tuple) else caso}")
    print(f"→ {que}: {bien} de {len(casos)}\n")


if __name__ == "__main__":
    modelo = sys.argv[1] if len(sys.argv) > 1 else los_que_escriben()[0]
    hace_dano = lambda caso: segunda_opinion.hace_dano(*caso, modelo)
    ya_contesta = lambda texto: segunda_opinion.ya_contesta(texto, OBJECION, modelo)
    medir("objeciones que hacen daño", BUENAS, hace_dano, lambda cuanto: cuanto >= HACE_DANO)
    medir("objeciones que solo molestan", MALAS, hace_dano, lambda cuanto: cuanto < HACE_DANO)
    cita_bien = lambda caso: segunda_opinion.cita_bien(caso[1], caso[0], modelo)
    medir("objeciones que citan bien", CITAN_BIEN, cita_bien, lambda cuanto: cuanto >= CITA_BIEN)
    medir("objeciones que tergiversan", CITAN_MAL, cita_bien, lambda cuanto: cuanto < CITA_BIEN)
    lado = lambda caso: segunda_opinion.del_mismo_lado(caso[1], caso[0], modelo)
    medir("frases que siguen de su lado", SIGUEN, lado, lambda cuanto: cuanto >= DEL_MISMO_LADO)
    medir("frases que se pasan al otro", SE_PASAN, lado, lambda cuanto: cuanto < DEL_MISMO_LADO)
    contraria = lambda caso: segunda_opinion.lleva_la_contraria(caso[1], caso[0], modelo)
    medir("réplicas que llevan la contraria", EN_CONTRA, contraria, lambda cuanto: cuanto >= DEL_OTRO_LADO)
    medir("réplicas que se cambian de bando", A_FAVOR, contraria, lambda cuanto: cuanto < DEL_OTRO_LADO)
    medir("textos que ya la contestan", CONTESTAN, ya_contesta, lambda cuanto: cuanto >= YA_CONTESTADA)
    medir("textos que no la contestan", NO_CONTESTAN, ya_contesta, lambda cuanto: cuanto < YA_CONTESTADA)
