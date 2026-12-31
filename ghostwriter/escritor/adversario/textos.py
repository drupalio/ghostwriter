"""Lo que se le pide al modelo que intenta echar abajo un ensayo."""

from __future__ import annotations

from ghostwriter.ia.esquemas import TXT, lista, obj, uno_de

# Por dónde se puede atacar una afirmación. Al modelo le sirve para no decir siempre lo mismo; al autor, para saber qué arreglar
POR_DONDE = {
    "salto": "la prueba es cierta, pero no demuestra eso",
    "otra explicación": "lo que dice la prueba puede deberse a otra cosa",
    "excepción": "hay un caso en que no se cumple, y los documentos lo dejan ver",
    "choque": "otra prueba, u otra parte del texto, dice lo contrario",
    "olvido": "calla un coste, un plazo, un riesgo o a alguien a quien perjudica",
}
EN_CONTRA = """Lees un trozo de un documento para preparar la defensa de quien NO está de acuerdo con una tesis. Sus frases van
numeradas. Devuelve los números de las que no le convienen a esa tesis: datos que apuntan a lo contrario, límites, condiciones,
excepciones, razones de la otra parte, y cuánto tarda y cuánto cuesta cada opción.
- Cada frase se citará sola: elige las que se entienden sin las demás.
- Una frase que le da la razón a la tesis no sirve, aunque sea importante.
- Como mucho {cuantas}, de la más dañina a la menos. Si no hay ninguna, la lista vacía.
Devuelve JSON: {{"frases": [números]}}."""
_ATACA = f"""Eres el miembro más duro de un tribunal: tu trabajo es echar abajo lo que defiende un texto, con honradez y con sus
propios documentos en la mano. {{que_te_dan}} Por cada una que tenga un punto débil, devuelve tu mejor objeción:
- «contra»: el número de la afirmación.
- «por_donde»: {"; ".join(f"«{clave}», {dice}" for clave, dice in POR_DONDE.items())}.
- «objecion»: una o dos frases. Di qué falla en ESA afirmación, hablando del asunto y no de quien escribe: «El examen deja fuera a quien trabaja»,
  y no «usted olvida a quien trabaja». No vale nada que se le pueda decir a cualquier texto: «faltan datos», «es
  subjetivo», «habría que estudiarlo más».
- «pruebas»: los números de las PRUEBAS que te dan la razón; vacía, si solo es un razonamiento.
- No inventes cifras, estudios, nombres ni hechos: los únicos que existen son los de las PRUEBAS.
- Dos objeciones no dicen lo mismo. Si una afirmación aguanta, sáltatela: tres objeciones buenas valen más que ocho flojas.
Devuelve JSON con la lista «objeciones», de la más dañina a la menos."""
ATACA_UN_PLAN = _ATACA.format(que_te_dan="Te dan sus afirmaciones, numeradas, y las pruebas.")
ATACA_UN_TEXTO = _ATACA.format(
    que_te_dan="Te dan sus pruebas, lo que defiende y el texto, con las frases numeradas: las frases son las afirmaciones. Busca "
    "también dónde una parte contradice a otra, y qué dato del propio texto echa abajo lo que defiende. Lo que el texto concede o cuenta como "
    "razón de la otra parte no lo afirma él: no lo ataques."
)
REPLICA = """El autor de un texto quiere convencer de una cosa. Tú eres quien se le opone, delante de un tribunal, y solo puedes usar sus
pruebas. Contesta por este orden:
- «se_opone»: qué prefiere quien no está de acuerdo con el autor: la opción que el autor descarta, retrasa o critica.
- «gana»: en qué es mejor ESA opción, o qué le pasa a la del autor, según las pruebas: cuánto tarda cada una, cuánto cuesta, qué pasa mientras
  tanto, a quién deja sin nada. Una línea por cosa.
- «objecion»: la réplica que más daño le hace al autor, en una o dos frases que empiezan por «Quien prefiere» y la opción de
  «se_opone»: «Quien prefiere … dirá que …». Junta dos pruebas que él no haya puesto juntas. Sin cifras ni hechos que no estén en
  ellas. Recuerda de qué lado estás: no critiques la opción de «se_opone».
- «pruebas»: los números de las que usas.
Devuelve JSON."""
AGUANTA = """Eres el director de una tesis. Te dan lo que defiende un texto, sus pruebas y las objeciones que le ha hecho el
tribunal. Escribe lo que defiende de manera que las objeciones ya no lo tumben: dilo solo para los casos, el plazo o las condiciones
que las pruebas demuestran, y reconoce lo que haya que reconocer.
- Una sola frase, clara, de menos de cuarenta palabras, que alguien aún pueda discutir. Sigue estando del mismo lado.
- Sin cifras, nombres ni hechos que no estén en las pruebas.
- Si ya aguanta como está, devuélvela igual.
Devuelve JSON: {"tesis": "…", "que_cambia": "en una frase, qué ha cambiado y por qué"}."""

CONTESTA = """Al leerla, alguien ha respondido esto:
{objeciones}
Escribe SOLO un párrafo nuevo, que irá al final de la escena, de sesenta a ciento veinte palabras. Di la objeción con tus palabras y con su
mejor razón, sin ridiculizarla, como algo que dicen otros («Se dirá que…»), y contéstala con las pruebas. Si en algo tiene razón,
reconócelo y di hasta dónde vale lo que defiendes. No repitas lo que la escena ya dice."""
CONCLUYE = """que esta última escena concluya lo que de verdad ha quedado demostrado, y no más. Lo que defiende el texto es: «{tesis}».
Esto es lo que le han objetado:
{objeciones}
Di qué queda en pie, para qué casos o con qué condiciones, y qué no se puede asegurar todavía. El autor acaba del mismo lado que empezó:
reconocer un límite no es darle la razón al otro. No cuentes las objeciones una por una ni la hagas más larga."""


def esquema(cuantas):
    """`cuantas`: afirmaciones que se pueden atacar."""
    return obj(
        objeciones=lista(
            obj(
                contra={"type": "integer", "minimum": 1, "maximum": cuantas},
                por_donde=uno_de(list(POR_DONDE)),
                objecion=TXT,
                pruebas=lista({"type": "integer"}),
            ),
            8,
        )
    )


UNA_REPLICA = obj(se_opone=TXT, gana=lista(TXT, 4), objecion=TXT, pruebas=lista({"type": "integer"}))
TESIS_NUEVA = obj(tesis=TXT, que_cambia=TXT)
