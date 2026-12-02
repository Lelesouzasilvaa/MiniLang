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
    parser.add_argument(
        "--step-limit",
        type=int,
        default=None,
        help="limite maximo de instrucoes da VM"
    )

    options = parser.parse_args(arguments)

    if options.step_limit is not None and options.step_limit <= 0:
        parser.error("--step-limit deve ser maior que zero")

    text = read_text(options.bytecode, sys.stderr)
    if text is None:
        return EXECUTION_FAILED

    return run_bytecode(
        text,
        sys.stdout,
        sys.stderr,
        step_limit=options.step_limit
    )


if __name__ == "__main__":
    sys.exit(main())
