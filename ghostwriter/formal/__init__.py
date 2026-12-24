"""El validador formal: comprueba con Lean 4 que los hechos de una historia no se contradicen.

    estado.py   pasa lo que dice la historia al contrato «estado-formal»: solo hechos, ninguna conclusión
    lean.py     se lo da al programa compilado desde la carpeta `lean/` y recoge su «dictamen-formal»

El núcleo (Z3) y Lean miran lo mismo por separado. El núcleo busca: es rápido y ayuda mientras se escribe. Lean
certifica: sus reglas llevan una demostración de lo que garantizan. Si no coinciden, hay un fallo en uno de los dos.
"""
