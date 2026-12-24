# De dónde salen las rimas

`rimas.txt.gz` está hecho con los diccionarios de español (`es_ES` y `es_MX`) del proyecto **RLA-ES**, los mismos que usa
LibreOffice para corregir la ortografía: <https://github.com/sbosio/rla-es>. Son el trabajo de Santiago Bosio y de muchas
otras personas. Se distribuyen bajo GPL 3, LGPL 3 o MPL 1.1, cada una «o posterior», a elegir.

Aquí se usan bajo la **Mozilla Public License 2.0** (<https://www.mozilla.org/MPL/2.0/>), y bajo esa licencia está también
`rimas.txt.gz`. No cambia la licencia del resto de Ghostwriter, que es MIT.

Lo que se ha cambiado: están todas las formas de cada palabra (plurales, femeninos, verbos conjugados), ordenadas por cómo
riman. Es un texto comprimido, y `hacer.py` es el programa que lo hace.

`comunes.txt`, la lista de las palabras que salen primero, es de Ghostwriter.
