"""Compila um arquivo MiniLang e executa o bytecode gerado

    python main.py programa.min
"""

import argparse
import sys

from minilang.compiler.compiler import COMPILATION_FAILED, compile_source
from minilang.compiler.inspection import add_inspection_options, print_diagnostics, print_stages
from minilang.files import read_text
from minilang.vm.runner import run_bytecode


def main(arguments=None) -> int:
    parser = argparse.ArgumentParser(description="Compila um arquivo MiniLang e executa o bytecode gerado")
    parser.add_argument("source", help="arquivo-fonte .min")
    parser.add_argument(
        "--step-limit",
        type=int,
        default=None,
        help="limite maximo de instrucoes da VM"
    )
    parser.add_argument("--trace", action="store_true", help="mostra a execucao passo a passo da VM")
    add_inspection_options(parser)
    options = parser.parse_args(arguments)
    if options.step_limit is not None and options.step_limit <= 0:
        parser.error("--step-limit deve ser maior que zero")

    source = read_text(options.source, sys.stderr)
    if source is None:
        return COMPILATION_FAILED

    result = compile_source(source)
    # as etapas vao pro stderr pra nao misturar com a saida do programa
    print_stages(result, options, sys.stderr)

    if result.diagnostics:
        print_diagnostics(result.diagnostics, sys.stderr)
        return COMPILATION_FAILED

    # a VM recebe o artefato desta compilacao, ja serializado. Nenhum .bc do disco é lido aqui
    return run_bytecode(
        result.artifact.to_json(),
        sys.stdout,
        sys.stderr,
        step_limit=options.step_limit
    )


if __name__ == "__main__":
    sys.exit(main())
