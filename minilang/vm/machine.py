"""Máquina virtual de pilha: executa as instruções de um artefato de bytecode

So conhece o pacote bytecode. Nao sabe nada de token, AST ou símbolo.
"""

from ..bytecode import opcodes
from .errors import ExecutionError

STEP_LIMIT = 1_000_000      # protege contra laço infinito


def divide(left: int, right: int) -> int:
    # o // do Python arredonda pra baixo (-7 // 2 da -4). A MiniLang trunca em direcao a zero
    quotient = abs(left) // abs(right)
    if (left < 0) != (right < 0):
        return -quotient
    return quotient


OPERATIONS = {
    opcodes.ADD: lambda left, right: left + right,
    opcodes.SUB: lambda left, right: left - right,
    opcodes.MUL: lambda left, right: left * right,
    opcodes.DIV: divide,
    opcodes.LT: lambda left, right: left < right,
    opcodes.LE: lambda left, right: left <= right,
    opcodes.GT: lambda left, right: left > right,
    opcodes.GE: lambda left, right: left >= right,
    opcodes.EQ: lambda left, right: left == right,
    opcodes.NE: lambda left, right: left != right,
    opcodes.AND: lambda left, right: left and right,
    opcodes.OR: lambda left, right: left or right,
}


def type_name(value) -> str:
    # type() e nao isinstance: em Python True tambem é int, e na MiniLang nao
    if type(value) is bool:
        return "bool"
    return "int"


class VirtualMachine:

    def __init__(self, artifact, step_limit: int = STEP_LIMIT, trace=None):
        self.artifact = artifact
        self.step_limit = step_limit
        self.trace = trace
        self.reset()

    def reset(self) -> None:
        self.pc = 0
        self.stack = []
        self.memory = [None] * len(self.artifact.memory_types)      # None = posicao ainda nao escrita
        self.output = []                                            # uma linha por print

    def run(self) -> list:
        """Executa do zero ate o HALT e devolve as linhas impressas"""
        self.reset()
        instructions = self.artifact.instructions

        for _ in range(self.step_limit):
            if not 0 <= self.pc < len(instructions):
                self.fail(f"posicao de instrucao invalida: {self.pc}")

            instruction = instructions[self.pc]
            if self.trace is not None:
                print(
                    f"[trace] PC={self.pc} | {instruction} | pilha={self.stack!r}",
                    file=self.trace
                )

            if instruction.opcode == opcodes.HALT:
                return self.output

            self.execute(instruction)

        self.fail(f"limite de {self.step_limit} passos excedido")

    def execute(self, instruction) -> None:
        opcode = instruction.opcode
        argument = instruction.argument
        next_pc = self.pc + 1

        if opcode == opcodes.PUSH_INT:
            self.push_constant(argument, "int")
        elif opcode == opcodes.PUSH_BOOL:
            self.push_constant(argument, "bool")
        elif opcode == opcodes.LOAD:
            self.load(argument)
        elif opcode == opcodes.STORE:
            self.store(argument)
        elif opcode in opcodes.BINARY:
            self.binary(opcode)
        elif opcode == opcodes.PRINT:
            self.print_value()
        elif opcode == opcodes.JMP:
            next_pc = self.jump_target(argument)
        elif opcode == opcodes.JMP_FALSE:
            # o booleano sai da pilha nos dois caminhos
            target = self.jump_target(argument)
            if not self.pop("bool"):
                next_pc = target
        else:
            self.fail(f"instrucao invalida: {opcode}")

        self.pc = next_pc

    # --- Uma função por instrução ---
    def push_constant(self, value, expected: str) -> None:
        if value is None or type_name(value) != expected:
            self.fail(f"instrucao invalida: argumento {value!r} nao é {expected}")
        self.stack.append(value)

    def load(self, position) -> None:
        self.check_memory_position(position)
        value = self.memory[position]
        if value is None:
            self.fail(f"leitura da posicao {position}, que ainda nao foi escrita")
        self.stack.append(value)

    def store(self, position) -> None:
        self.check_memory_position(position)
        self.memory[position] = self.pop(self.artifact.memory_types[position])

    def binary(self, opcode: str) -> None:
        # o operando direito foi empilhado por ultimo, entao sai primeiro
        right = self.pop()
        left = self.pop()

        if opcode in opcodes.EQUALITY:
            expected = type_name(left)      # qualquer tipo, desde que os dois sejam iguais
        elif opcode in opcodes.LOGICAL:
            expected = "bool"
        else:
            expected = "int"

        if type_name(left) != expected or type_name(right) != expected:
            self.fail(f"tipos incompativeis em {opcode}: {type_name(left)} e {type_name(right)}")

        if opcode == opcodes.DIV and right == 0:
            self.fail("divisao por zero")

        self.stack.append(OPERATIONS[opcode](left, right))

    def print_value(self) -> None:
        value = self.pop()
        if type(value) is bool:
            self.output.append("true" if value else "false")
        else:
            self.output.append(str(value))

    # --- Conferências ---
    def pop(self, expected: str = None):
        if not self.stack:
            self.fail("pilha insuficiente")

        value = self.stack.pop()
        if expected is not None and type_name(value) != expected:
            self.fail(f"tipos incompativeis: esperado {expected}, encontrado {type_name(value)}")
        return value

    def check_memory_position(self, position) -> None:
        if type(position) is not int or not 0 <= position < len(self.memory):
            self.fail(f"posicao de memoria invalida: {position!r}")

    def jump_target(self, target) -> int:
        if type(target) is not int or not 0 <= target < len(self.artifact.instructions):
            self.fail(f"destino de salto invalido: {target!r}")
        return target

    def fail(self, message: str) -> None:
        position = None
        if 0 <= self.pc < len(self.artifact.source_map):
            position = self.artifact.source_map[self.pc]
        raise ExecutionError(message, self.pc, position)
