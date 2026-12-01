"""Análise semântica: vínculos, tipos, escopos e diagnósticos (seção C do trabalho final)"""

import pytest

from minilang.compiler.common.diagnostics import Phase
from minilang.compiler.semantic.symbols import format_symbols
from minilang.compiler.semantic.types import Type
from minilang.compiler.syntax.tree_printer import format_tree

from tests.support import analyze


def positions(diagnostics) -> list:
    return [(d.line, d.column) for d in diagnostics]


VALID = [
    "",
    "int x; bool b; print(x); print(b);",
    "int x; x = 2 + 3 * 4; print(x);",
    "bool b; b = 1 < 2 == true;",
    "int n; bool ativo; n = 2; ativo = true; while (ativo AND (n > 0)) { print(n); n = n - 1; } print(n == 0);",
    "int x; { int x; }",                                   # sombreamento nao é redeclaracao
    "print(1); int x; x = 2;",                             # declaracao depois de comando
    "if (false) { print(1 / 0); }",                        # divisao por zero é problema da execucao
    "for (int i; i < 3; i = i + 1) { print(i); }",
]


@pytest.mark.parametrize("source", VALID)
def test_valid_program_has_no_diagnostics(source):
    _, _, diagnostics = analyze(source)
    assert diagnostics == []


# (fonte, posicoes esperadas, trecho que precisa aparecer na mensagem)
INVALID = [
    # casos da seção G
    ("print(y);", [(1, 7)], "'y' nao foi declarado"),
    ("int x; bool x;", [(1, 13)], "ja foi declarado em 1:5"),
    ("int x; x = true;", [(1, 8)], "'x' é int e a expressao atribuida é bool"),
    ("print(1 == true);", [(1, 9)], "encontrado int e bool"),
    ("if (1) { print(7); }", [(1, 1)], "condicao do 'if' deve ser bool"),
    ("if (false) { print(y); }", [(1, 20)], "'y' nao foi declarado"),
    ("z = y + 1;", [(1, 1), (1, 5)], "'z' nao foi declarado"),

    # uma regra de tipo por grupo de operador
    ("print(1 + true);", [(1, 9)], "operador '+' exige int e int"),
    ("print(true < false);", [(1, 12)], "operador '<' exige int e int"),
    ("print(1 AND 2);", [(1, 9)], "operador 'AND' exige bool e bool"),
    ("print(true != 0);", [(1, 12)], "exige int e int, ou bool e bool"),

    # condicoes
    ("while (1 + 2) { }", [(1, 1)], "condicao do 'while' deve ser bool"),
    ("for (; 1; ) { }", [(1, 1)], "condicao do 'for' deve ser bool"),
    ("if (true) { } else { print(y); }", [(1, 28)], "'y' nao foi declarado"),

    # escopos
    ("x = 1; int x;", [(1, 1)], "'x' nao foi declarado"),                   # uso antes da declaracao
    ("{ int a; } { a = 1; }", [(1, 14)], "'a' nao foi declarado"),          # blocos irmaos
    ("for (int i; i < 3; i = i + 1) { } i = 0;", [(1, 35)], "'i' nao foi declarado"),
    ("int x; { int y; int y; }", [(1, 21)], "ja foi declarado em 1:14"),
]


@pytest.mark.parametrize("source, expected, cause", INVALID)
def test_invalid_program(source, expected, cause):
    _, _, diagnostics = analyze(source)

    assert positions(diagnostics) == expected
    assert cause in diagnostics[0].message
    assert all(d.phase is Phase.SEMANTIC for d in diagnostics)


# um erro anterior nao pode gerar outro: o tipo ERRO passa adiante calado
NO_CASCADE = [
    ("print(y + 1 < 2 AND true);", [(1, 7)]),
    ("int x; x = y;", [(1, 12)]),
    ("int x; x = 1 + true;", [(1, 14)]),
    ("if (y) { }", [(1, 5)]),
]


@pytest.mark.parametrize("source, expected", NO_CASCADE)
def test_error_does_not_cascade(source, expected):
    _, _, diagnostics = analyze(source)
    assert positions(diagnostics) == expected


def test_redeclaration_keeps_the_first_symbol():
    program, symbols, _ = analyze("int x; bool x; x = 1;")
    first, second, assignment = program.items

    assert len(symbols) == 1
    assert symbols[0].type is Type.INT
    assert second.symbol is None
    assert assignment.symbol is first.symbol


SHADOWING = """int x;
x = 7;
{
    print(x);
    bool x;
    x = true;
    print(x);
}
print(x);
"""


def test_shadowing_example_of_section_c():
    program, symbols, diagnostics = analyze(SHADOWING)
    block = program.items[2]
    outer, inner = symbols

    assert diagnostics == []
    assert (outer.name, outer.type, inner.name, inner.type) == ("x", Type.INT, "x", Type.BOOL)

    assert block.items[0].value.symbol is outer         # antes da declaracao local
    assert block.items[2].symbol is inner               # x = true
    assert block.items[3].value.symbol is inner
    assert program.items[3].value.symbol is outer       # fora do bloco volta para o externo


def test_annotated_tree_of_the_assignment_example_3_4():
    program, symbols, _ = analyze("int x;\nx = 2 + 3 * 4;\nprint(x);\n")

    assert format_symbols(symbols) == "s0  x  int  declarado em 1:5"
    assert format_tree(program, annotated=True).split("\n") == [
        "Programa",
        "|-- Declaracao(int x) [s0, int, 1:5]",
        "|-- Atribuicao(x) [s0, int, 2:1]",
        "|   +-- Binaria(+) [int, 2:7]",
        "|       |-- Inteiro(2) [int, 2:5]",
        "|       +-- Binaria(*) [int, 2:11]",
        "|           |-- Inteiro(3) [int, 2:9]",
        "|           +-- Inteiro(4) [int, 2:13]",
        "+-- Saida [3:1]",
        "    +-- Variavel(x) [s0, int, 3:7]",
    ]
