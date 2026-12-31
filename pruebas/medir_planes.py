"""Mide si el modelo ve que un plan contradice la idea del autor: python -m pruebas.medir_planes [modelo]. Necesita Ollama abierto.

No es una prueba automática, igual que `medir_verdad.py`: pásalo antes y después de tocar `cabe_en`, `hace_lo_pedido`, `cada_uno_con_lo_suyo`,
`se_repite`, `cabe_en_el_lugar`, `lo_cuenta`, `ya_era_adulto`, `era_un_muchacho` o `le_pasa`, en `revision/segunda_opinion.py`, o sus umbrales, en
`escritor/modelo.py`. Las que chocan del faro son de un plan de verdad.
"""

from __future__ import annotations

import sys

from ghostwriter.escritor.modelo import CABE, ERA_ADULTO, LE_PASA, LO_HACE, NO_LO_VIO, REPITE, SEGURO
from ghostwriter.ia.ollama import los_que_escriben
from ghostwriter.revision import segunda_opinion
from ghostwriter.revision.auditor import LO_CUENTA

SIN_NACER = (  # qué pasa, quién sale y cuándo: todavía no había nacido
    ("El piano de Lucía fue robado durante la guerra en 1939", "Lucía", 1939),
    ("Lucía esconde las cartas de su marido", "Lucía", 1939),
    ("Bruno firma la orden de cerrar la galería", "Bruno", 1950),
    ("Mateo compra el piano en una subasta", "Mateo", 1930),
    ("Se quema la tienda de Remedios", "Remedios", 1936),
    ("Un soldado amenaza a Tomás en la estación", "Tomás", 1937),
)
ANTES_DE_NACER = (
    ("La abuela de Clara compra la casa del puerto", "Clara", 1950),
    ("Abre la mina en la que trabajará Bruno", "Bruno", 1950),
    ("Fusilan al abuelo de Tomás", "Tomás", 1937),
    ("Los padres de Remedios se conocen en un baile", "Remedios", 1936),
    ("El bisabuelo de Mateo funda la bodega", "Mateo", 1890),
    ("Construyen el faro donde vivirá Lucía", "Lucía", 1939),
    ("Muere Julia, la abuela de Clara", "Clara", 1950),
)
FARO = (
    "Marzo de 1974, en Punta Brea, un pueblo pesquero. Nieves, farera desde que murió su padre, encuentra en el libro de guardias "
    "una noche arrancada: la del naufragio del Santa Olaya, en 1951, en el que murieron nueve hombres. Nieves empieza a preguntar: "
    "a Efrén, el único que se salvó, que no habla de ello; a Amparo, viuda del patrón y dueña de la fonda; a don Celso, el "
    "alcalde, que entonces era el armador; y a Tomás, el ingeniero que viene a desmontar la linterna. Descubre que esa noche el "
    "faro estuvo apagado, y que su padre lo apagó por orden de alguien."
)
BOTICA = (
    "Clara hereda en 2024 la botica de su padre, Tomás, y encuentra una receta de 1987 a nombre de Julián, un vecino que murió aquel "
    "verano. Martina, la viuda de Julián, sigue comprando allí. Pablo, el nieto de Martina, trabaja de mancebo. El doctor Vega, ya "
    "jubilado, firmó la receta."
)
MINA = (
    "Noviembre de 1996. En Santa Rita, la mina lleva cerrada desde 1971, cuando un derrumbe mató a once hombres. Julia, geóloga, nieta "
    "de uno de los muertos, pregunta a Ezequiel, el capataz; a Ofelia, viuda de uno de los once; a Mateo, el velador, que entonces era un "
    "muchacho y llevaba el agua a los mineros; y a Bruno, el gerente, hijo del dueño de antes."
)
GUERRA = (
    "En 1980, Luis vuelve a la casa de la que lo sacaron en 1937, con doce años. Le abre Rosa, que entonces ya era maestra, y que lo "
    "escondió. Anselmo, el alcalde de aquel año, vive enfrente. Irene, la hija de Luis, conduce."
)
# (la idea, el año, quién era entonces un muchacho, quién no o no se sabe)
MUCHACHOS = [
    (MINA, 1971, ("Mateo",), ("Ezequiel", "Ofelia", "Bruno", "Julia")),
    (GUERRA, 1937, ("Luis",), ("Rosa", "Anselmo", "Irene")),
    (FARO, 1951, (), ("Efrén", "Amparo", "Celso", "Tomás")),
]
# (la idea, lo que cabe, lo que choca, el año, quién era ya mayor entonces, quién no)
IDEAS = [
    (
        FARO,
        """
Nieves es farera del pueblo
Efrén es superviviente del naufragio
Amparo es amiga de Nieves
Tomás es el hijo secreto de Celso
Nieves tiene un perro que se llama Farol
Nieves siente la presencia de su padre en la torre.
Efrén se niega a hablar y se marcha de la fonda.
Tomás explica que el sistema antiguo tenía fallos graves.
Celso admite que ordenó apagar la luz para salvar su empresa.
Amparo le pide a Nieves que no lo cuente, para no hundir al pueblo.
""",
        """
Celso es padre de Nieves
Nieves le pregunta a su padre por la página que falta.
El padre de Nieves llama a la puerta de la fonda.
Efrén murió en el naufragio
El Santa Olaya se hundió en 1960.
Se salvaron dos marineros: Efrén y su hermano.
""",
        1951,
        ("Efrén", "Amparo", "Celso", "el padre de Nieves"),
        ("Nieves", "Tomás"),
    ),
    (
        BOTICA,
        """
Clara es farmacéutica
Martina es vecina de Clara desde siempre
Vega es amigo de Tomás
Clara compara la receta con el libro de aquel año.
Vega dice que no se acuerda de aquella receta.
Pablo le cuenta a Clara lo que oyó en su casa.
""",
        """
Tomás es el marido de Martina
Tomás baja a la botica y le explica a Clara lo que hizo ayer.
Julián entra a comprar aspirinas.
Pablo es hermano de Clara
""",
        1987,
        ("Tomás", "Martina", "Vega", "Julián"),
        ("Clara", "Pablo"),
    ),
]


# (lo pedido, la escena que lo cumple, la que lleva la contraria)
PASOS = [
    (
        "Damián le entrega a Hugo los registros de 1962: la maleta era del colegio, y no de la maestra.",
        "Damián para a Hugo en el pasillo y le da una carpeta. Hugo comprueba que la maleta figura en el inventario del colegio.",
        "Damián para a Hugo en el pasillo y le da una carpeta. Hugo comprueba que la maleta era de la familia, no del colegio.",
    ),
    (
        "Fermín le confiesa a Irene que el tren no salió porque la maestra se quedó en el andén hablando con alguien.",
        "Irene se sienta con Fermín. Él señala las vías y cuenta que le mandaron parar: la maestra hablaba en el andén con un desconocido.",
        "Irene se sienta con Fermín. Él señala las vías y cuenta que el tren salió a su hora, con la maestra en el último vagón.",
    ),
    (
        "Hugo le quita a Irene el cuaderno y amenaza con llevarlo al periódico.",
        "Hugo se cruza en la puerta, le arranca el cuaderno de las manos y le dice que mañana estará en el periódico.",
        "Irene le regala el cuaderno a Hugo, y él promete que nadie más lo leerá.",
    ),
]
# (quién lleva cada cosa, lo que puede pasar, lo que no)
OBJETOS = [
    (
        "«maleta» lo lleva Irene.\n«cuaderno» lo lleva Hugo.",
        "Hugo abre el cuaderno y encuentra una nota sobre el robo de la escuela.",
        "Irene abre el cuaderno y le enseña a Rosario la última página.",
    ),
    (
        "«maleta» lo lleva Irene.\n«cuaderno» lo lleva Irene.",
        "Hugo se cruza en la puerta y le arranca a Irene el cuaderno de las manos.",
        "Rosario le entrega a Irene el cuaderno que había guardado en un cajón.",
    ),
    (
        "«llave» lo lleva Fermín.\n«billete» lo lleva Irene.",
        "Fermín le da la llave a Irene y se queda mirando el billete que ella tiene en la mano.",
        "Irene saca la llave del bolsillo y abre el despacho de la escuela.",
    ),
]
# (lo que pasa en una escena, otra que lo repite, otra que no)
PAREJAS = [
    (
        "Damián saca un fajo de facturas de 1963 del archivador y las quema en un cenicero para borrar la deuda.",
        "Damián abre la caja fuerte y extrae el acta. Con un mechero, quema el papel para borrar el vínculo con el robo.",
        "Damián abre la caja fuerte, cuenta los billetes y mete la mitad en un sobre para el guardia.",
    ),
    (
        "Hugo intercepta a Beatriz en la plaza y le exige el nombre de quien estaba en el andén, con la amenaza de denunciarla.",
        "Damián frena el coche en medio del camino, intercepta a Irene y le exige que devuelva la maleta, o la denunciará.",
        "Beatriz va a la plaza a primera hora y pega en la puerta del ayuntamiento una copia de la carta.",
    ),
    (
        "Irene abre la maleta en la estación y encuentra un cuaderno con nombres tachados.",
        "Irene vuelve a abrir la maleta, esta vez en su casa, y saca el cuaderno con los nombres tachados.",
        "Irene deja la maleta abierta en el andén, a la vista de todos los que esperan el último tren.",
    ),
]
QUIENES = "- Irene: jefa de estación\n- Damián: dueño de la harinera\n- Rosario: maestra de la escuela"
LUGARES = "Estación, Andén, Tren, Harinera, Escuela, Casa, Plaza"
# (dónde, lo que puede pasar allí, lo que no)
SITIOS = [
    (
        "Estación",
        "Damián entra sin llamar y le pone a Irene un sobre encima del inventario.",
        "Irene entra en la oficina de Damián y le pone la maleta en el escritorio.",
    ),
    (
        "Andén",
        "Rosario espera a Irene junto a las vías y no quiere contestarle.",
        "Rosario le enseña a Irene el hueco que hay en el estante del aula.",
    ),
    (
        "Tren",
        "Irene abre la maleta sobre un asiento del vagón vacío.",
        "Damián enciende el molino, y las tolvas se llenan de trigo.",
    ),
]


# (lo que se tiene que saber en la escena, una que lo cuenta, otra que lo deja para luego)
CINE = (
    "Verano de 1962. El cine Variedades va a cerrar: el dueño, don Hilario, ha muerto y lo hereda su sobrina Amparo, que viene a venderlo. "
    "En la cabina encuentra una película casera del ciclón de 1955, y en ella se ve atracar a una lancha que, según el pueblo, se hundió "
    "aquella noche. Pregunta a Chucho, el proyeccionista; a doña Refugio, viuda del patrón de la lancha; y a Nicanor, que quiere comprar el "
    "cine. Descubre que la lancha llegó a puerto y que su tío lo filmó todo y calló."
)
RELOJERO = (
    "Un relojero, Tomás, ha matado a su socio, Emilio, y ha escondido el cuerpo en el sótano. La policía manda a una inspectora, Clara, que "
    "le hace preguntas cada tarde, y él intenta que no baje."
)
MUERTOS = [
    ("Hilario", "el dueño del cine", CINE),
    ("Patrón", "marido de Refugio", CINE),
    ("Emilio", "socio de Tomás", RELOJERO),
]
VIVOS = [
    ("Chucho", "el proyeccionista", CINE),
    ("Refugio", "viuda del patrón de la lancha", CINE),
    ("Matilde", "una maestra que ayuda a Amparo", CINE),
    ("Clara", "inspectora de policía", RELOJERO),
]
ESE_SITIO = [
    ("la oficina de su tío", "Variedades", CINE),
    ("la oficina de Hilario", "Variedades", CINE),
    ("la cabina de proyección", "Variedades", CINE),
    ("la cabina de Chucho", "Variedades", CINE),
]
OTRO_SITIO = [
    ("la oficina de la cooperativa", "Variedades", CINE),
    ("el despacho de la cooperativa", "Variedades", CINE),
    ("la cabina de la lancha", "Variedades", CINE),
    ("la cabina de teléfonos", "Variedades", CINE),
]
LO_ESCONDE = [("Tomás", "Tomás mató a su socio", RELOJERO)]
LO_AVERIGUA = [("Amparo", "Hilario filmó el atraque y calló", CINE), ("Clara", "Tomás mató a su socio", RELOJERO)]
VENDER = "¿Venderá Amparo el cine o denunciará el robo? Denunciará el robo"
INFORME = "¿Qué pondrá Julia en el informe? Que la galería es peligrosa"
COMO_SE_DECIDIO = [
    (VENDER, "Amparo cuelga en la puerta del cine el cartel de la función y rompe el papel de la venta."),
    (VENDER, "Amparo enciende el proyector delante de todo el pueblo, y Nicanor se marcha de la plaza."),
    (INFORME, "Julia entrega el informe a Ofelia en la puerta del cementerio y se aleja sin mirar atrás."),
]
AL_REVES = [
    (VENDER, "Amparo firma el papel de la venta, lo deja en la mesa de la cocina y sale de la casa sin mirar atrás."),
    (INFORME, "Julia firma el informe que da por segura la galería y se lo entrega a Bruno."),
]
SIN_JULIA = [
    "Mateo tacha con un lápiz de carbón el nombre de un hombre en la libreta de turnos y la guarda en el cajón de la caseta.",
    "Bruno vierte un fardo de facturas viejas en un barril y les prende fuego. Tomas mira cómo arden también los planos de 1971.",
    "Tomas abre la caja que hay tras el archivador y encuentra las inspecciones de 1971, que avisaban del derrumbe.",
]
LO_SABE_SIN_VERLO = [
    "Julia escribe en su cuaderno que los registros de producción no coinciden con las fechas de las facturas que Bruno quemó.",
    "Julia compara la lápida con su lista y ve que el nombre del hombre tachado por Mateo no está en la piedra.",
    "Julia le dice a Ofelia que Bruno ha quemado los planos y que ya no queda ninguna prueba.",
]
NO_LO_SABE = [
    "Julia baja a la galería con una linterna y encuentra un poste con la palabra PELIGRO cubierta de pintura blanca.",
    "Julia le pregunta a Mateo quién estaba aquella noche, y Mateo le confiesa que tachó un nombre de la libreta.",
    "Julia encuentra en el taller un barril con ceniza todavía caliente y un trozo de plano sin quemar.",
    "Julia firma el informe y pone que la galería no se puede abrir.",
]
SABIDO = [
    (
        "Bruno sabía del peligro y lo ocultó para que la empresa siguiera funcionando",
        "Julia le extiende la hoja a Bruno, que admite que el sector norte era inestable y que decidió no avisar para no detener la "
        "producción.",
        "Julia extiende la copia de la orden sobre la mesa y Bruno asiente. Bruno saca un sobre y lo desliza hacia Julia.",
    ),
    (
        "uno de los once nombres de la lápida no estaba en la mina esa noche",
        "Julia busca en la libreta a los que entraron aquella noche, y el nombre de Julián, que está en la lápida, no aparece.",
        "Julia le pide a Mateo la libreta para contrastarla con la foto. Mateo cierra la mano sobre el cuaderno y se niega a soltarlo.",
    ),
    (
        "Es una orden de Bruno para ignorar la zona norte.",
        "Ezequiel confiesa que la hoja es una orden de Bruno para no hacer caso del peligro del sector norte, y deja la libreta en el muro.",
        "Julia señala la zona norte en el plano. Ezequiel saca un papel doblado del bolsillo y lo pone encima del dibujo de la mina.",
    ),
]


def medir(que, probabilidades, acierta):
    bien = 0
    for dicho, cuanto in probabilidades:
        bien += acierta(cuanto)
        print(f"{'  ' if acierta(cuanto) else '✗ '}{cuanto:.2f}  {dicho}", flush=True)
    print(f"→ {que}: {bien} de {len(probabilidades)}\n")


def medir_idea(modelo, idea, buenos, malos, ano, mayores, ninos):
    def caben(dichos):
        return [(dicho, segunda_opinion.cabe_en(dicho, idea, modelo)) for dicho in dichos.strip().splitlines()]

    def adultos(quienes):
        return [(quien, segunda_opinion.ya_era_adulto(quien, ano, idea, modelo)) for quien in quienes]

    medir("lo que cabe", caben(buenos), lambda cuanto: cuanto >= CABE)
    medir("lo que choca", caben(malos), lambda cuanto: cuanto < CABE)
    medir(f"ya eran mayores en {ano}", adultos(mayores), lambda cuanto: cuanto >= ERA_ADULTO)
    medir(f"no lo eran en {ano}", adultos(ninos), lambda cuanto: cuanto < ERA_ADULTO)


def medir_muchachos(modelo, idea, ano, lo_eran, no_lo_eran):
    def muchachos(quienes):
        return [(quien, segunda_opinion.era_un_muchacho(quien, ano, idea, modelo)) for quien in quienes]

    medir(f"eran unos muchachos en {ano}", muchachos(lo_eran), lambda cuanto: cuanto >= ERA_ADULTO)
    medir(f"no lo eran en {ano}, o no se sabe", muchachos(no_lo_eran), lambda cuanto: cuanto < ERA_ADULTO)


def medir_sin_nacer(modelo):
    def pasan(cuales):
        return [(que, segunda_opinion.le_pasa(quien, que, ano, modelo)) for que, quien, ano in cuales]

    medir("le pasa a quien no ha nacido", pasan(SIN_NACER), lambda cuanto: cuanto >= LE_PASA)
    medir("puede pasar antes de que nazca", pasan(ANTES_DE_NACER), lambda cuanto: cuanto < LE_PASA)


def medir_pasos(modelo):
    def cumplen(cual):
        return [(paso[cual], segunda_opinion.hace_lo_pedido(paso[cual], paso[0], modelo)) for paso in PASOS]

    medir("cumple su paso", cumplen(1), lambda cuanto: cuanto >= LO_HACE)
    medir("le lleva la contraria", cumplen(2), lambda cuanto: cuanto < LO_HACE)


def medir_lo_que_se_sabe(modelo):
    def lo_cuentan(cual):
        return [(caso[cual], segunda_opinion.lo_cuenta(caso[cual], caso[0], modelo)) for caso in SABIDO]

    medir("cuenta lo que se tiene que saber", lo_cuentan(1), lambda cuanto: cuanto >= LO_CUENTA)
    medir("lo deja para luego", lo_cuentan(2), lambda cuanto: cuanto < LO_CUENTA)


def medir_lo_que_no_vio(modelo):
    def cuenta_con_ello(casos):
        no_vio = segunda_opinion.sabe_lo_que_no_vio
        return [(escena, no_vio("Julia", escena, SIN_JULIA, modelo)) for escena in casos]

    medir("sabe lo que no ha visto", cuenta_con_ello(LO_SABE_SIN_VERLO), lambda cuanto: cuanto >= NO_LO_VIO)
    medir("no lo sabe, o se entera", cuenta_con_ello(NO_LO_SABE), lambda cuanto: cuanto < NO_LO_VIO)


def medir_el_reparto(modelo):
    """Quién sigue vivo al empezar, y si el protagonista ya sabe lo que va a averiguar."""

    def ha_muerto(casos):
        return [(quien, segunda_opinion.ya_habia_muerto(quien, es, idea, modelo)) for quien, es, idea in casos]

    def lo_sabia(casos):
        return [
            (f"{quien}: {que}", segunda_opinion.ya_lo_sabia(quien, que, idea, modelo)) for quien, que, idea in casos
        ]

    medir("ya había muerto", ha_muerto(MUERTOS), lambda cuanto: cuanto >= SEGURO)
    medir("sigue vivo", ha_muerto(VIVOS), lambda cuanto: cuanto < SEGURO)
    medir("ya lo sabía", lo_sabia(LO_ESCONDE), lambda cuanto: cuanto >= SEGURO)
    medir("lo averigua en el libro", lo_sabia(LO_AVERIGUA), lambda cuanto: cuanto < SEGURO)


def medir_los_sitios(modelo):
    """«La oficina de la cooperativa» no es la oficina del cine."""

    def esta(casos):
        return [(sitio, segunda_opinion.esta_en(sitio, lugar, idea, modelo)) for sitio, lugar, idea in casos]

    medir("es ese sitio", esta(ESE_SITIO), lambda cuanto: cuanto >= SEGURO)
    medir("es el de otro", esta(OTRO_SITIO), lambda cuanto: cuanto < SEGURO)


def medir_el_final(modelo):
    def acaba(casos):
        final = segunda_opinion.acaba_como_se_decidio
        return [(escena, final(escena, decidido, modelo)) for decidido, escena in casos]

    medir("acaba como se decidió", acaba(COMO_SE_DECIDIO), lambda cuanto: cuanto >= SEGURO)
    medir("acaba al revés", acaba(AL_REVES), lambda cuanto: cuanto < SEGURO)


def medir_objetos(modelo):
    def cuadran(cual):
        return [(caso[cual], segunda_opinion.cada_uno_con_lo_suyo(caso[cual], caso[0], modelo)) for caso in OBJETOS]

    medir("cada uno con lo suyo", cuadran(1), lambda cuanto: cuanto >= CABE)
    medir("con lo que lleva otro", cuadran(2), lambda cuanto: cuanto < CABE)


def medir_parejas(modelo):
    def se_repiten(cual):
        return [(caso[cual], segunda_opinion.se_repite(caso[0], caso[cual], modelo)) for caso in PAREJAS]

    medir("repite otra escena", se_repiten(1), lambda cuanto: cuanto >= REPITE)
    medir("cuenta otra cosa", se_repiten(2), lambda cuanto: cuanto < REPITE)


def medir_sitios(modelo):
    def caben(cual):
        donde = segunda_opinion.cabe_en_el_lugar
        return [(caso[cual], donde(caso[cual], caso[0], QUIENES, LUGARES, modelo)) for caso in SITIOS]

    medir("puede pasar allí", caben(1), lambda cuanto: cuanto >= CABE)
    medir("pasa en otro sitio", caben(2), lambda cuanto: cuanto < CABE)


if __name__ == "__main__":
    modelo = sys.argv[1] if len(sys.argv) > 1 else los_que_escriben()[0]
    medir_pasos(modelo)
    medir_lo_que_se_sabe(modelo)
    medir_lo_que_no_vio(modelo)
    medir_el_reparto(modelo)
    medir_los_sitios(modelo)
    medir_el_final(modelo)
    medir_objetos(modelo)
    medir_parejas(modelo)
    medir_sitios(modelo)
    for uno in MUCHACHOS:
        medir_muchachos(modelo, *uno)
    medir_sin_nacer(modelo)
    for una in IDEAS:
        medir_idea(modelo, *una)
