"""El motor predictivo: cadenas de Markov por niveles que aprenden de los textos del escritor.

    M0  director.py     qué cadenas intervienen, con qué textos y para qué
    M1  léxica          qué palabra sigue a otras               fichas.py
    M2  sintáctica      qué clase de palabra sigue a otras      gramatica.py
    M3  semántica       qué hecho sigue a otros en una escena   hechos.py, con el grafo narrativo
    M4  discursiva      qué clase de frase, de párrafo y de escena sigue a otra    discurso.py
    M5  estilística     cómo escribe un autor, un personaje, un narrador…          perfil.py

Todas son la misma cadena (cadena.py) con otros estados. Dan probabilidades, no verdades: lo que es posible en la
historia lo dice el núcleo, y lo que es correcto, el escritor.
"""
