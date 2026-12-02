import pytest

from minilang.compiler.lexical.lexer import Lexer
from minilang.compiler.lexical.tokens import TokenType


def scan(source: str):
    tokens, diagnostics = Lexer(source).scan_tokens()
    return tokens, [(d.lexeme, d.line, d.column) for d in diagnostics]


TOKENIZATION = [
    # palavras reservadas e identificadores
    ("int bool print if else while for", "KW_INT KW_BOOL KW_PRINT KW_IF KW_ELSE KW_WHILE KW_FOR EOF"),
    ("true false", "BOOL_LITERAL BOOL_LITERAL EOF"),
    ("AND OR", "AND OR EOF"),
    ("int intx ifx while", "KW_INT IDENT IDENT KW_WHILE EOF"),
    ("ANDx trueValue ORa falsey", "IDENT IDENT IDENT IDENT EOF"),
    ("and or True Int IF", "IDENT IDENT IDENT IDENT IDENT EOF"),
    ("_ _a a_1 A1", "IDENT IDENT IDENT IDENT EOF"),

    # numeros: o sinal é um token separado
    ("0 7 45 007", "INT_LITERAL INT_LITERAL INT_LITERAL INT_LITERAL EOF"),
    ("007 -10 +7", "INT_LITERAL MINUS INT_LITERAL PLUS INT_LITERAL EOF"),
    ("2total total-2", "INT_LITERAL IDENT IDENT MINUS INT_LITERAL EOF"),

    # operadores: o maior lexema vence
    ("+ - * /", "PLUS MINUS STAR SLASH EOF"),
    ("< <= > >= == !=", "LESS LESS_EQUAL GREATER GREATER_EQUAL EQUAL_EQUAL BANG_EQUAL EOF"),
    ("= == ===", "ASSIGN EQUAL_EQUAL EQUAL_EQUAL ASSIGN EOF"),
    ("intx===007;", "IDENT EQUAL_EQUAL ASSIGN INT_LITERAL SEMICOLON EOF"),

    # delimitadores encostados sao lexemas separados
    ("(){});", "LPAREN RPAREN LBRACE RBRACE RPAREN SEMICOLON EOF"),
    ("{print(x);}", "LBRACE KW_PRINT LPAREN IDENT RPAREN SEMICOLON RBRACE EOF"),

    # comentarios e espaços somem
    ("", "EOF"),
    ("//", "EOF"),
    ("// comentário com acentuação", "EOF"),
    ("x=1 // fim", "IDENT ASSIGN INT_LITERAL EOF"),
    ("int\tx;", "KW_INT IDENT SEMICOLON EOF"),
]

POSITIONS = [
    ("int\n  valor", "KW_INT@1:1 IDENT@2:3 EOF@2:8"),
    ("@x", "IDENT@1:2 EOF@1:3"),
    ("// comentario\n  while", "KW_WHILE@2:3 EOF@2:8"),

    # TAB avança uma coluna so
    ("\tprint", "KW_PRINT@1:2 EOF@1:7"),

    # CRLF conta uma quebra, CR ou NL sozinhos tambem
    ("int\r\nx", "KW_INT@1:1 IDENT@2:1 EOF@2:2"),
    ("a\rb", "IDENT@1:1 IDENT@2:1 EOF@2:2"),
    ("x;\r\n", "IDENT@1:1 SEMICOLON@1:2 EOF@2:1"),
]

DIAGNOSTICS = [
    ("@x", [("@", 1, 1)]),
    ("! @ !=", [("!", 1, 1), ("@", 1, 3)]),
    ("vãlor", [("ã", 1, 2)]),
    ("@@@", [("@", 1, 1), ("@", 1, 2), ("@", 1, 3)]),
    ("int x;\r\n  #", [("#", 2, 3)]),
    ("// @ ! # dentro de comentario nao conta", []),
]


@pytest.mark.parametrize("source, expected", TOKENIZATION)
def test_tokenization(source, expected):
    tokens, _ = scan(source)
    assert " ".join(token.type.value for token in tokens) == expected


@pytest.mark.parametrize("source, expected", POSITIONS)
def test_positions(source, expected):
    tokens, _ = scan(source)
    assert " ".join(f"{t.type.value}@{t.line}:{t.column}" for t in tokens) == expected


@pytest.mark.parametrize("source, expected", DIAGNOSTICS)
def test_diagnostics(source, expected):
    _, diagnostics = scan(source)
    assert diagnostics == expected


def test_empty_source_is_only_eof_at_1_1():
    tokens, diagnostics = scan("")
    assert [(t.type, t.lexeme, t.line, t.column) for t in tokens] == [
        (TokenType.EOF, "", 1, 1)
    ]
    assert diagnostics == []


def test_assignment_example_3_2():
    """A sequencia de tokens da seção 3.2 do enunciado, no mesmo formato"""
    tokens, diagnostics = scan("int x;\nx = 2 + 3 * 4;\nprint(x);\n")

    assert diagnostics == []
    assert [str(token) for token in tokens] == [
        'KW_INT("int") 1:1', 'IDENT("x") 1:5', 'SEMICOLON(";") 1:6',
        'IDENT("x") 2:1', 'ASSIGN("=") 2:3', 'INT_LITERAL("2") 2:5',
        'PLUS("+") 2:7', 'INT_LITERAL("3") 2:9', 'STAR("*") 2:11',
        'INT_LITERAL("4") 2:13', 'SEMICOLON(";") 2:14',
        'KW_PRINT("print") 3:1', 'LPAREN("(") 3:6',
        'IDENT("x") 3:7', 'RPAREN(")") 3:8', 'SEMICOLON(";") 3:9',
        'EOF("") 4:1',
    ]
