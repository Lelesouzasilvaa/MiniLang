"""Gerador de bytecode: expansão da RI, resolução dos saltos e os campos do artefato (seção F)"""

import pytest

from minilang.bytecode import opcodes
from minilang.compiler.codegen.bytecode_generator import OPCODE_BY_OPERATOR

from tests.support import generate_bytecode


def listing(source: str) -> list:
    return generate_bytecode(source).listing().split("\n")


def test_assignment_example_3_7():
    artifact = generate_bytecode("int x;\nx = 2 + 3 * 4;\nprint(x);\n")

    assert artifact.listing().split("\n") == [
        "PUSH_INT 0", "STORE 0",
        "PUSH_INT 3", "PUSH_INT 4", "MUL", "STORE 1",
        "PUSH_INT 2", "LOAD 1", "ADD", "STORE 2",
        "LOAD 2", "STORE 0",
        "LOAD 0", "PRINT",
        "HALT",
    ]
    assert artifact.memory_types == ["int", "int", "int"]       # s0, t1 e t2


PROGRAMS = [
    # fonte vazio tambem termina em HALT
    ("", ["HALT"]),
    ("print(true);", ["PUSH_BOOL true", "PRINT", "HALT"]),
    ("bool b;", ["PUSH_BOOL false", "STORE 0", "HALT"]),

    # o rotulo do fim do if aponta pra instrucao seguinte, aqui o HALT
    ("if (true) { print(1); }", ["PUSH_BOOL true", "JMP_FALSE 4", "PUSH_INT 1", "PRINT", "HALT"]),
    ("if (1 < 2) { print(1); } else { print(2); }",
     ["PUSH_INT 1", "PUSH_INT 2", "LT", "STORE 0", "LOAD 0", "JMP_FALSE 9",
      "PUSH_INT 1", "PRINT", "JMP 11",
      "PUSH_INT 2", "PRINT",
      "HALT"]),

    # o JMP do fim do laço volta pro calculo da condicao (indice 2)
    ("int n; while (n < 2) { n = n + 1; }",
     ["PUSH_INT 0", "STORE 0",
      "LOAD 0", "PUSH_INT 2", "LT", "STORE 1", "LOAD 1", "JMP_FALSE 15",
      "LOAD 0", "PUSH_INT 1", "ADD", "STORE 2", "LOAD 2", "STORE 0",
      "JMP 2",
      "HALT"]),

    ("for (;;) { }", ["JMP 0", "HALT"]),
]


@pytest.mark.parametrize("source, expected", PROGRAMS)
def test_listing(source, expected):
    assert listing(source) == expected


@pytest.mark.parametrize("operator, opcode", list(OPCODE_BY_OPERATOR.items()))
def test_every_operator_has_its_opcode(operator, opcode):
    if opcode in opcodes.LOGICAL:
        source = f"print(true {operator} false);"
    else:
        source = f"print(8 {operator} 2);"

    # empilha esquerda, empilha direita, opera: a VM tira primeiro o operando direito
    assert listing(source)[:3] in (["PUSH_INT 8", "PUSH_INT 2", opcode], ["PUSH_BOOL true", "PUSH_BOOL false", opcode])
    assert opcode in opcodes.BINARY


def test_one_memory_position_per_symbol_and_temporary():
    artifact = generate_bytecode("int x; bool b; b = x < 1; { int x; x = 5; }")

    # s0 int, s1 bool, t1 bool, s2 int (o x de dentro é outro simbolo)
    assert artifact.memory_types == ["int", "bool", "bool", "int"]


def test_source_map_points_to_the_operator_of_a_division():
    artifact = generate_bytecode("print(1 / 0);")
    division = [i for i, instruction in enumerate(artifact.instructions) if instruction.opcode == opcodes.DIV][0]

    assert artifact.source_map[division] == (1, 9)
    assert artifact.source_map[-1] is None          # o HALT nao vem de nenhum trecho do fonte
