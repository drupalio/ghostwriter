"""Lo primero que corre en la app instalada. Sin órdenes, abre los textos de Documentos; con ellas, es el `ghostwriter` de
la terminal."""

import sys

from ghostwriter.terminal.principal import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["escritorio"]))
