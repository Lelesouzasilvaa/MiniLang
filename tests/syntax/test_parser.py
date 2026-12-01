"""Testes do parser. As árvores são comparadas em uma linha: o rótulo do nó e, entre colchetes, os filhos"""

import pytest

from minilang.compiler.syntax.parser import ParseError, Parser
from minilang.compiler.lexical.tokens import TokenType
from minilang.compiler.syntax.tree_printer import format_tree

from tests.support import compact, parse, tokenize


def test_cursor():
    parser = Parser(tokenize("x;"))
    assert not parser.match(TokenType.PLUS)
    assert parser.match(TokenType.IDENT)

    with pytest.raises(ParseError) as raised:
        parser.expect(TokenType.IDENT, "identificador")
    assert str(raised.value.diagnostic) == "1:2: esperado identificador, encontrado ';'"

    parser.advance()
    assert parser.advance().type is TokenType.EOF       # advance nunca passa do EOF
    assert parser.at_end()


EXPRESSIONS = [
    # Trabalho 02, slide 6
    ("2 + 3 * 4", "Binaria(+)[Inteiro(2), Binaria(*)[Inteiro(3), Inteiro(4)]]"),
    ("(2 + 3) * 4", "Binaria(*)[Binaria(+)[Inteiro(2), Inteiro(3)], Inteiro(4)]"),
    ("10 - 3 - 2", "Binaria(-)[Binaria(-)[Inteiro(10), Inteiro(3)], Inteiro(2)]"),
    ("((x))", "Variavel(x)"),
    # Comparação e operadores lógicos
    ("x + 1 < 10", "Relacional(<)[Binaria(+)[Variavel(x), Inteiro(1)], Inteiro(10)]"),
    ("a OR b AND c", "Binaria(OR)[Variavel(a), Binaria(AND)[Variavel(b), Variavel(c)]]"),
    ("a OR b OR c", "Binaria(OR)[Binaria(OR)[Variavel(a), Variavel(b)], Variavel(c)]"),
    ("(true OR false) AND false", "Binaria(AND)[Binaria(OR)[Booleano(true), Booleano(false)], Booleano(false)]"),
    # igualdade fica abaixo da relacional: uma de cada por nivel
    ("1 < 2 == true", "Relacional(==)[Relacional(<)[Inteiro(1), Inteiro(2)], Booleano(true)]"),
    ("1 == 2 < 3", "Relacional(==)[Inteiro(1), Relacional(<)[Inteiro(2), Inteiro(3)]]"),
]


@pytest.mark.parametrize("source, expected", EXPRESSIONS)
def test_expression(source, expected):
    parser = Parser(tokenize(source))
    node = parser.expression()
    assert parser.at_end()
    assert compact(node) == expected


PROGRAMS = [
    ("", "Programa"),
    ("print(y);", "Programa[Saida[Variavel(y)]]"),
    ("int x;\nx = 2 + 3 * 4;\nprint(x);",
     "Programa[Declaracao(int x), Atribuicao(x)[Binaria(+)[Inteiro(2), Binaria(*)[Inteiro(3), Inteiro(4)]]], "
     "Saida[Variavel(x)]]"),
    ("{ int y; { } }", "Programa[Bloco[Declaracao(int y), Bloco]]"),
    ("if (1 < 2) {} else {}", "Programa[If[Relacional(<)[Inteiro(1), Inteiro(2)], Bloco, Bloco]]"),
    ("while (x > 0) { }", "Programa[While[Relacional(>)[Variavel(x), Inteiro(0)], Bloco]]"),
    ("for (;;) { }", "Programa[For[Bloco]]"),
    ("for (int i; i < 3; i = i + 1) { }",
     "Programa[For[Declaracao(int i), Relacional(<)[Variavel(i), Inteiro(3)], "
     "Atribuicao(i)[Binaria(+)[Variavel(i), Inteiro(1)]], Bloco]]"),
    # declaracao pode vir depois de comando
    ("print(1); int x; x = 2;", "Programa[Saida[Inteiro(1)], Declaracao(int x), Atribuicao(x)[Inteiro(2)]]"),
    # para encadear um if, ele vai dentro do bloco do else
    ("if (a) { } else { if (b) { } }", "Programa[If[Variavel(a), Bloco, Bloco[If[Variavel(b), Bloco]]]]"),
]


@pytest.mark.parametrize("source, expected", PROGRAMS)
def test_program(source, expected):
    program, diagnostics = parse(source)
    assert diagnostics == []
    assert compact(program) == expected


SYNTAX_ERRORS = [
    ("print(2 + );", "1:11: esperado numero, 'true', 'false', identificador ou '(', encontrado ')'"),
    ("x = 1 < 2 < 3;", "1:11: esperado ';', encontrado '<'"),
    ("print((2 + 3);", "1:14: esperado ')', encontrado ';'"),
    ("print(x)", "1:9: esperado ';', encontrado fim da entrada"),
    ("5 = x;", "1:1: esperado comando ('int', 'bool', 'print', 'if', 'while', 'for', '{' ou identificador), "
               "encontrado '5'"),
    ("}", "1:1: esperado fim da entrada, encontrado '}'"),
    ("{ int x;", "1:9: esperado '}', encontrado fim da entrada"),
    ("for (int i; i < 3) { }", "1:18: esperado ';', encontrado ')'"),
    # casos invalidos da seção G do trabalho final
    ("if (true) print(1);", "1:11: esperado '{', encontrado 'print'"),
    ("int x = 2;", "1:7: esperado ';', encontrado '='"),
    ("print(-7);", "1:7: esperado numero, 'true', 'false', identificador ou '(', encontrado '-'"),
    ("print(1 < 2 < 3);", "1:13: esperado ')', encontrado '<'"),
    ("print(true == false == false);", "1:21: esperado ')', encontrado '=='"),
    ("while (x) print(1);", "1:11: esperado '{', encontrado 'print'"),
    ("if (true) { } else print(1);", "1:20: esperado '{', encontrado 'print'"),
    # dois erros: a análise para no primeiro
    ("print(2 + ); x = ;", "1:11: esperado numero, 'true', 'false', identificador ou '(', encontrado ')'"),
]


@pytest.mark.parametrize("source, message", SYNTAX_ERRORS)
def test_syntax_error(source, message):
    program, diagnostics = parse(source)
    assert program is None
    assert len(diagnostics) == 1
    assert str(diagnostics[0]) == message


def test_deep_nesting_becomes_a_diagnostic():
    program, diagnostics = parse("print(" + "(" * 1000 + "1" + ")" * 1000 + ");")
    assert program is None
    assert diagnostics[0].message == "expressao aninhada demais"


EXAMPLE = "int x;\nx = 2 + 3 * 4;\nprint(x);\n"


def test_tree_of_the_assignment_example_3_3():
    program, _ = parse(EXAMPLE)
    assert format_tree(program).split("\n") == [
        "Programa",
        "|-- Declaracao(int x)",
        "|-- Atribuicao(x)",
        "|   +-- Binaria(+)",
        "|       |-- Inteiro(2)",
        "|       +-- Binaria(*)",
        "|           |-- Inteiro(3)",
        "|           +-- Inteiro(4)",
        "+-- Saida",
        "    +-- Variavel(x)",
    ]


def test_every_node_knows_its_position():
    program, _ = parse(EXAMPLE)
    declaration, assignment, output = program.items
    addition = assignment.value

    assert (declaration.token.line, declaration.token.column) == (1, 5)     # o nome, nao o 'int'
    assert (assignment.token.line, assignment.token.column) == (2, 1)
    assert (addition.token.line, addition.token.column) == (2, 7)           # o operador
    assert (output.token.line, output.token.column) == (3, 1)
