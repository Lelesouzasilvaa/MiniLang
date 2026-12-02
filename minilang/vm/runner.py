"""Executa um artefato e escreve o resultado: o que vm.py e main.py têm em comum"""

from ..bytecode.artifact import Artifact, ArtifactError
from .errors import ExecutionError
from .machine import VirtualMachine

EXECUTION_FAILED = 2        # codigo de saida quando a VM para com erro


def run_bytecode(text: str, output, errors, step_limit=None) -> int:
    """Recebe o artefato em JSON. A saída do programa vai para output e os diagnósticos para errors"""
    try:
        artifact = Artifact.from_json(text)
    except ArtifactError as error:
        print(f"[execucao] {error}", file=errors)
        return EXECUTION_FAILED

    if step_limit is None:
        machine = VirtualMachine(artifact)
    else:
        machine = VirtualMachine(artifact, step_limit=step_limit)
    failure = None
    try:
        machine.run()
    except ExecutionError as error:
        failure = error

    # o que foi impresso antes de um erro tambem sai, e sai antes do diagnostico
    for line in machine.output:
        print(line, file=output)
    output.flush()

    if failure is not None:
        print(f"[execucao] {failure}", file=errors)
        return EXECUTION_FAILED
    return 0
