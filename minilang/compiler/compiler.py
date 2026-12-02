"""O compilador inteiro em uma função: roda as fases em ordem e para na primeira que tiver erro"""

from dataclasses import dataclass, field

from .codegen.bytecode_generator import BytecodeGenerator
from .common.diagnostics import Diagnostic, Phase
from .ir.generator import IRGenerator
from .lexical.lexer import Lexer
from .semantic.analyzer import SemanticAnalyzer
from .syntax.parser import Parser

COMPILATION_FAILED = 1      # codigo de saida quando a compilacao tem erro

TOO_DEEP = Diagnostic(Phase.SEMANTIC, 1, 1, "expressao longa demais para este compilador")


@dataclass
class Compilation:
    """O que cada fase produziu. O que vem depois de uma fase com erro fica None"""
    tokens: list = None
    program: object = None      # a AST, anotada depois da análise semântica
    symbols: list = None
    records: list = None        # a RI
    artifact: object = None     # o bytecode: so existe se nao houve nenhum erro
    diagnostics: list = field(default_factory=list)
    memory_map: list = field(default_factory=list)


def compile_source(source: str) -> Compilation:
    result = Compilation()

    result.tokens, result.diagnostics = Lexer(source).scan_tokens()
    if result.diagnostics:
        return result

    result.program, result.diagnostics = Parser(result.tokens).parse()
    if result.diagnostics:
        return result

    try:
        result.symbols, result.diagnostics = SemanticAnalyzer().analyze(result.program)
        if result.diagnostics:
            return result

        result.records = IRGenerator().generate(result.program)
        generator = BytecodeGenerator()
        result.artifact = generator.generate(result.records)
        result.memory_map = generator.memory_map()
    except RecursionError:
        # uma expressao com centenas de operadores vira uma arvore funda demais pra percorrer
        return Compilation(tokens=result.tokens, diagnostics=[TOO_DEEP])
    return result
