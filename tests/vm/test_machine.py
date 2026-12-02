"""Máquina virtual: todo bytecode aqui é escrito à mão, sem passar pelo compilador"""

import os
import subprocess
import sys

import pytest

from minilang.bytecode.artifact import Artifact, Instruction
from minilang.vm.errors import ExecutionError
from minilang.vm.machine import VirtualMachine


def machine(program: list, memory_types=(), step_limit=1000) -> VirtualMachine:
    """program é uma lista de tuplas: ("PUSH_INT", 2), ("ADD",), ..."""
    instructions = [Instruction(*step) for step in program]
    source_map = [(1, index + 1) for index in range(len(instructions))]     # coluna = indice + 1, so pra conferir
    return VirtualMachine(Artifact(instructions, list(memory_types), source_map), step_limit)


def run(program: list, memory_types=()) -> list:
    return machine(program, memory_types).run()


EXAMPLE_3_7 = """
{
  "version": 1,
  "instructions": [
    {"op": "PUSH_INT", "arg": 0}, {"op": "STORE", "arg": 0},
    {"op": "PUSH_INT", "arg": 3}, {"op": "PUSH_INT", "arg": 4}, {"op": "MUL"}, {"op": "STORE", "arg": 1},
    {"op": "PUSH_INT", "arg": 2}, {"op": "LOAD", "arg": 1}, {"op": "ADD"}, {"op": "STORE", "arg": 2},
    {"op": "LOAD", "arg": 2}, {"op": "STORE", "arg": 0},
    {"op": "LOAD", "arg": 0}, {"op": "PRINT"},
    {"op": "HALT"}
  ],
  "memory_types": ["int", "int", "int"],
  "source_map": [null, null, null, null, null, null, null, null, null, null, null, null, null, null, null]
}
"""


def test_assignment_example_read_from_json_prints_14():
    assert VirtualMachine(Artifact.from_json(EXAMPLE_3_7)).run() == ["14"]


def test_empty_program_ends_without_output():
    assert run([("HALT",)]) == []


# (opcode, esquerda, direita, linha impressa)
BINARY = [
    ("ADD", 7, 2, "9"),
    ("SUB", 7, 2, "5"),
    ("SUB", 2, 7, "-5"),            # esquerda - direita, nao o contrario
    ("MUL", 7, 2, "14"),
    ("DIV", 7, 2, "3"),
    ("DIV", 2, 7, "0"),
    ("DIV", -7, 2, "-3"),           # trunca em direcao a zero
    ("DIV", 7, -2, "-3"),
    ("DIV", -7, -2, "3"),
    ("DIV", 0, 5, "0"),
    ("LT", 1, 2, "true"), ("LT", 2, 2, "false"),
    ("LE", 2, 2, "true"), ("LE", 3, 2, "false"),
    ("GT", 3, 2, "true"), ("GT", 2, 2, "false"),
    ("GE", 2, 2, "true"), ("GE", 1, 2, "false"),
    ("EQ", 2, 2, "true"), ("EQ", 1, 2, "false"),
    ("EQ", True, True, "true"), ("EQ", True, False, "false"),
    ("NE", 1, 2, "true"), ("NE", False, False, "false"),
    ("AND", True, True, "true"), ("AND", True, False, "false"), ("AND", False, True, "false"),
    ("OR", False, False, "false"), ("OR", False, True, "true"), ("OR", True, False, "true"),
]


def push(value) -> tuple:
    if type(value) is bool:
        return ("PUSH_BOOL", value)
    return ("PUSH_INT", value)


@pytest.mark.parametrize("opcode, left, right, expected", BINARY)
def test_binary_instruction(opcode, left, right, expected):
    assert run([push(left), push(right), (opcode,), ("PRINT",), ("HALT",)]) == [expected]


def test_print_writes_one_line_per_value():
    program = [("PUSH_INT", 0), ("PRINT",), ("PUSH_BOOL", False), ("PRINT",), ("PUSH_INT", 42), ("PRINT",), ("HALT",)]
    assert run(program) == ["0", "false", "42"]


def test_load_copies_and_store_consumes():
    vm = machine([("PUSH_INT", 5), ("STORE", 0), ("LOAD", 0), ("LOAD", 0), ("ADD",), ("STORE", 1),
                  ("LOAD", 1), ("PRINT",), ("HALT",)], ["int", "int"])

    assert vm.run() == ["10"]
    assert vm.memory == [5, 10]
    assert vm.stack == []


def test_jmp_skips_instructions():
    assert run([("JMP", 3), ("PUSH_INT", 1), ("PRINT",), ("PUSH_INT", 2), ("PRINT",), ("HALT",)]) == ["2"]


@pytest.mark.parametrize("condition, expected", [(False, ["9"]), (True, ["1", "9"])])
def test_jmp_false_consumes_the_condition_on_both_paths(condition, expected):
    vm = machine([("PUSH_BOOL", condition), ("JMP_FALSE", 4), ("PUSH_INT", 1), ("PRINT",),
                  ("PUSH_INT", 9), ("PRINT",), ("HALT",)])

    assert vm.run() == expected
    assert vm.stack == []


def test_loop_counts_down():
    # n = 3; while (n > 0) { print(n); n = n - 1; }
    program = [
        ("PUSH_INT", 3), ("STORE", 0),
        ("LOAD", 0), ("PUSH_INT", 0), ("GT",), ("JMP_FALSE", 13),
        ("LOAD", 0), ("PRINT",),
        ("LOAD", 0), ("PUSH_INT", 1), ("SUB",), ("STORE", 0),
        ("JMP", 2),
        ("HALT",),
    ]
    assert run(program, ["int"]) == ["3", "2", "1"]


# (programa, tipos da memoria, trecho da mensagem, indice da instrucao que falha)
FAILURES = [
    # divisao por zero
    ([("PUSH_INT", 1), ("PUSH_INT", 0), ("DIV",), ("HALT",)], [], "divisao por zero", 2),

    # instrucao invalida
    ([("NOPE",), ("HALT",)], [], "instrucao invalida", 0),
    ([("PUSH_INT", True), ("HALT",)], [], "instrucao invalida", 0),
    ([("PUSH_BOOL", 1), ("HALT",)], [], "instrucao invalida", 0),
    ([("PUSH_INT",), ("HALT",)], [], "instrucao invalida", 0),

    # posicao invalida
    ([("LOAD", 5), ("HALT",)], ["int"], "posicao de memoria invalida", 0),
    ([("PUSH_INT", 1), ("STORE", -1), ("HALT",)], ["int"], "posicao de memoria invalida", 1),
    ([("JMP", 99), ("HALT",)], [], "destino de salto invalido", 0),
    ([("PUSH_INT", 1), ("PRINT",)], [], "posicao de instrucao invalida", 2),          # faltou o HALT

    # leitura de posicao ainda nao escrita
    ([("LOAD", 0), ("HALT",)], ["int"], "ainda nao foi escrita", 0),

    # tipos incompativeis
    ([("PUSH_INT", 1), ("PUSH_BOOL", True), ("ADD",), ("HALT",)], [], "tipos incompativeis", 2),
    ([("PUSH_BOOL", True), ("PUSH_BOOL", False), ("LT",), ("HALT",)], [], "tipos incompativeis", 2),
    ([("PUSH_INT", 1), ("PUSH_BOOL", True), ("EQ",), ("HALT",)], [], "tipos incompativeis", 2),
    ([("PUSH_BOOL", True), ("STORE", 0), ("HALT",)], ["int"], "tipos incompativeis", 1),
    ([("PUSH_INT", 1), ("STORE", 0), ("HALT",)], ["bool"], "tipos incompativeis", 1),
    ([("PUSH_INT", 0), ("JMP_FALSE", 2), ("HALT",)], [], "tipos incompativeis", 1),

    # pilha insuficiente
    ([("PRINT",), ("HALT",)], [], "pilha insuficiente", 0),
    ([("PUSH_INT", 1), ("ADD",), ("HALT",)], [], "pilha insuficiente", 1),
]


@pytest.mark.parametrize("program, memory_types, cause, pc", FAILURES)
def test_execution_failure(program, memory_types, cause, pc):
    with pytest.raises(ExecutionError) as raised:
        run(program, memory_types)

    assert cause in raised.value.message
    assert raised.value.pc == pc


def test_failure_points_to_the_source_position():
    with pytest.raises(ExecutionError) as raised:
        run([("PUSH_INT", 1), ("PUSH_INT", 0), ("DIV",), ("HALT",)])

    assert raised.value.position == (1, 3)      # a entrada do source_map da instrucao 2
    assert str(raised.value) == "1:3: divisao por zero (instrucao 2)"


def test_output_printed_before_a_failure_is_kept():
    vm = machine([("PUSH_INT", 1), ("PRINT",), ("PUSH_INT", 1), ("PUSH_INT", 0), ("DIV",), ("HALT",)])

    with pytest.raises(ExecutionError):
        vm.run()
    assert vm.output == ["1"]


def test_step_limit_stops_an_infinite_loop():
    with pytest.raises(ExecutionError) as raised:
        machine([("JMP", 0), ("HALT",)], step_limit=50).run()

    assert "limite de 50 passos" in raised.value.message


def test_vm_does_not_import_the_compiler():
    code = "import sys, minilang.vm.machine; print(any(name.startswith('minilang.compiler.') for name in sys.modules))"
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=root)

    assert result.stdout.strip() == "False"
