"""El evaluador de ideas: lee una propuesta, la contrasta con la novela y dice qué le parece, y por qué.

    propuesta → entrada → descomponer → analizadores → contraste → formal → predictivo → veredicto → informe
                de qué    qué afirma    qué falla,     ¿seguro?    Lean     Markov       una tabla
                habla                   qué falta

Cada etapa es una función: recibe el `Caso` y lo que dejaron las anteriores, y devuelve un diccionario que se guarda. Por
eso una evaluación a medias se puede seguir otro día. Con Lean y con Markov solo habla por mensajes con contrato
(`Motores`): no sabe nada de lo que llevan dentro.

Dos reglas de la casa: la IA nunca decide, solo señala cosas que el código puede comprobar; y el estado final sale de
una tabla (`veredicto.py`), así que con los mismos hallazgos es siempre el mismo.
"""
