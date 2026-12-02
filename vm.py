"""Máquina virtual da MiniLang: executa um bytecode ja compilado, sem precisar do fonte

    python vm.py programa.bc
"""

import argparse
import sys

from minilang.files import read_text
from minilang.vm.runner import EXECUTION_FAILED, run_bytecode


def main(arguments=None) -> int:
    parser = argparse.ArgumentParser(description="Executa um arquivo de bytecode da MiniLang")
    parser.add_argument("bytecode", help="arquivo .bc gerado pelo compilador")
    parser.add_argument("--trace", action="store_true", help="mostra a execucao passo a passo da VM")
    options = parser.parse_args(arguments)

    text = read_text(options.bytecode, sys.stderr)
    if text is None:
        return EXECUTION_FAILED

    return run_bytecode(text, sys.stdout, sys.stderr, trace=options.trace)


if __name__ == "__main__":
    sys.exit(main())
