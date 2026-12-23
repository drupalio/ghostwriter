#!/usr/bin/env python3
"""Abre la app. Es lo mismo que «python -m ghostwriter app».

Se queda aquí porque la app que instalaron las versiones 1.0 y 1.0.1 arranca este archivo.
"""

import sys

from ghostwriter.terminal.principal import main

if __name__ == "__main__":
    sys.exit(main(["app", *sys.argv[1:]]))
