"""Gerador de bytecode: expande os registros da RI em instruções da VM e resolve os saltos

Duas passagens. A primeira gera as instruções, com o rótulo ainda como argumento dos saltos,
e anota em que índice cada rótulo caiu. A segunda troca os rótulos pelos índices.
"""

from ...bytecode import opcodes
from ...bytecode.artifact import Artifact, Instruction
from ..ir.instructions import BinaryOp, Constant, Copy, Goto, IfFalse, Label, Print
from ..semantic.types import Type

OPCODE_BY_OPERATOR = {
    "+": opcodes.ADD,
    "-": opcodes.SUB,
    "*": opcodes.MUL,
    "/": opcodes.DIV,
    "<": opcodes.LT,
    "<=": opcodes.LE,
    ">": opcodes.GT,
    ">=": opcodes.GE,
    "==": opcodes.EQ,
    "!=": opcodes.NE,
    "AND": opcodes.AND,
    "OR": opcodes.OR,
}


class BytecodeGenerator:

    def __init__(self):
        self.instructions = []
        self.source_map = []        # uma posicao por instrucao, na mesma ordem
        self.memory_types = []      # um tipo por posicao de memoria
        self.slots = {}             # simbolo ou temporario -> posicao de memoria
        self.label_index = {}       # rotulo -> indice da instrucao onde ele caiu

    def generate(self, records: list) -> Artifact:
        for record in records:
            self.expand(record)
        self.emit(opcodes.HALT, None, None)

        self.resolve_jumps()
        return Artifact(self.instructions, self.memory_types, self.source_map)

    # --- Primeira passagem ---
    def expand(self, record) -> None:
        if isinstance(record, Label):
            # rotulo nao vira instrucao: aponta pra proxima que for gerada
            self.label_index[record] = len(self.instructions)

        elif isinstance(record, Copy):
            self.push(record.source, record.position)
            self.emit(opcodes.STORE, self.slot(record.destination), record.position)

        elif isinstance(record, BinaryOp):
            self.push(record.left, record.position)
            self.push(record.right, record.position)
            self.emit(OPCODE_BY_OPERATOR[record.operator], None, record.position)
            self.emit(opcodes.STORE, self.slot(record.destination), record.position)

        elif isinstance(record, Print):
            self.push(record.value, record.position)
            self.emit(opcodes.PRINT, None, record.position)

        elif isinstance(record, IfFalse):
            self.push(record.value, record.position)
            self.emit(opcodes.JMP_FALSE, record.target, record.position)

        elif isinstance(record, Goto):
            self.emit(opcodes.JMP, record.target, record.position)

    def emit(self, opcode: str, argument, position) -> None:
        self.instructions.append(Instruction(opcode, argument))
        self.source_map.append(position)

    def push(self, operand, position) -> None:
        if isinstance(operand, Constant):
            if operand.type is Type.BOOL:
                self.emit(opcodes.PUSH_BOOL, operand.value, position)
            else:
                self.emit(opcodes.PUSH_INT, operand.value, position)
        else:
            self.emit(opcodes.LOAD, self.slot(operand), position)

    def slot(self, operand) -> int:
        # cada simbolo e cada temporario ganha a sua posicao na primeira vez que aparece
        if operand not in self.slots:
            self.slots[operand] = len(self.memory_types)
            self.memory_types.append(operand.type.value)
        return self.slots[operand]

    # --- Segunda passagem ---
    def resolve_jumps(self) -> None:
        for instruction in self.instructions:
            if instruction.opcode in opcodes.JUMPS:
                instruction.argument = self.label_index[instruction.argument]

    def memory_map(self) -> list:
        return [
            (position, str(operand), operand.type.value)
            for operand, position in self.slots.items()
        ]
