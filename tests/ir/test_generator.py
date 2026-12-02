"""Gerador de RI: a forma textual dos registros e as regras da seção E do trabalho final"""

import pytest

from minilang.compiler.ir.instructions import BinaryOp, Copy, IfFalse, Label, Print, format_ir

from tests.support import generate_ir


def text(source: str) -> list:
    return format_ir(generate_ir(source)).split("\n")


PROGRAMS = [
    # exemplo 3.5 do enunciado
    ("int x;\nx = 2 + 3 * 4;\nprint(x);\n",
     ["s0 = 0", "t1 = 3 * 4", "t2 = 2 + t1", "s0 = t2", "PRINT s0"]),

    # declaracao grava o valor padrao do tipo
    ("int x; bool b; print(x); print(b);", ["s0 = 0", "s1 = false", "PRINT s0", "PRINT s1"]),

    # esquerda antes da direita
    ("print(10 - 3 - 2);", ["t1 = 10 - 3", "t2 = t1 - 2", "PRINT t2"]),
    ("print(1 < 2 == true);", ["t1 = 1 < 2", "t2 = t1 == true", "PRINT t2"]),

    # AND e OR calculam os dois lados, sem curto-circuito
    ("print(false AND (1 / 0 > 0));", ["t1 = 1 / 0", "t2 = t1 > 0", "t3 = false AND t2", "PRINT t3"]),

    ("if (true) { print(1); }", ["IF_FALSE true GOTO L1", "PRINT 1", "L1:"]),
    ("if (1 < 2) { print(1); } else { print(2); }",
     ["t1 = 1 < 2", "IF_FALSE t1 GOTO L1", "PRINT 1", "GOTO L2", "L1:", "PRINT 2", "L2:"]),

    # o salto de volta cai antes do calculo da condicao
    ("int n; while (n < 2) { n = n + 1; }",
     ["s0 = 0", "L1:", "t1 = s0 < 2", "IF_FALSE t1 GOTO L2", "t2 = s0 + 1", "s0 = t2", "GOTO L1", "L2:"]),

    # sombreamento: dois simbolos diferentes com o mesmo nome
    ("int x; x = 7; { print(x); bool x; x = true; print(x); } print(x);",
     ["s0 = 0", "s0 = 7", "PRINT s0", "s1 = false", "s1 = true", "PRINT s1", "PRINT s0"]),

    # extensao: o for vira o mesmo laço do while, com o incremento no fim do corpo
    ("for (int i; i < 3; i = i + 1) { print(i); }",
     ["s0 = 0", "L1:", "t1 = s0 < 3", "IF_FALSE t1 GOTO L2", "PRINT s0", "t2 = s0 + 1", "s0 = t2", "GOTO L1", "L2:"]),
    ("for (;;) { }", ["L1:", "GOTO L1", "L2:"]),
]


@pytest.mark.parametrize("source, expected", PROGRAMS)
def test_textual_form(source, expected):
    assert text(source) == expected


def test_empty_program_has_no_records():
    assert generate_ir("") == []
    assert generate_ir("// so comentario\n{ }") == []


def test_nested_structures_get_different_labels():
    records = generate_ir("int a; while (a < 3) { if (a == 1) { print(a); } else { while (false) { } } a = a + 1; }")
    labels = [record.name for record in records if isinstance(record, Label)]

    assert sorted(labels) == ["L1", "L2", "L3", "L4", "L5", "L6"]


def test_records_remember_where_they_came_from():
    records = generate_ir("int x;\nx = 10 / 2;\nif (x > 1) {\n  print(x);\n}\n")
    declaration, division, assignment, comparison, jump, output, label = records

    assert isinstance(declaration, Copy) and declaration.position == (1, 5)
    assert isinstance(division, BinaryOp) and division.position == (2, 8)      # o operador
    assert assignment.position == (2, 1)
    assert comparison.position == (3, 7)
    assert isinstance(jump, IfFalse) and jump.position == (3, 1)
    assert isinstance(output, Print) and output.position == (4, 3)
    assert label.position is None
