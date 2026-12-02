"""Inspeção das etapas da compilação: as opções de linha de comando e a impressão de cada uma"""

from .ir.instructions import format_ir
from .semantic.symbols import format_symbols
from .syntax.tree_printer import format_tree

# opcao -> o que ela mostra
STAGES = {
    "tokens": "a sequencia de tokens",
    "ast": "a arvore sintatica",
    "simbolos": "a tabela de simbolos e a arvore anotada com os tipos",
    "ri": "a representacao intermediaria",
    "bytecode": "a listagem do bytecode e os tipos da memoria",
}


def add_inspection_options(parser) -> None:
    for name, description in STAGES.items():
        parser.add_argument("--" + name, action="store_true", help="mostra " + description)
    parser.add_argument("--tudo", action="store_true", help="mostra todas as etapas")


def print_stages(result, options, stream) -> None:
    """Imprime as etapas pedidas. Etapa que nao chegou a rodar por causa de erro é pulada"""
    def wanted(name: str) -> bool:
        return options.tudo or getattr(options, name)

    def section(title: str, text: str) -> None:
        print(f"== {title} ==", file=stream)
        print(text, file=stream)
        print(file=stream)

    if wanted("tokens") and result.tokens is not None:
        section("Tokens", "\n".join(str(token) for token in result.tokens))

    if wanted("ast") and result.program is not None:
        section("AST", format_tree(result.program))

    if wanted("simbolos") and result.symbols is not None:
        section("Tabela de simbolos", format_symbols(result.symbols))
        section("AST anotada", format_tree(result.program, annotated=True))

    if wanted("ri") and result.records is not None:
        section("Representacao intermediaria", format_ir(result.records))

    if wanted("bytecode") and result.artifact is not None:
        section("Bytecode", result.artifact.listing())
        section("Tipos da memoria", ", ".join(result.artifact.memory_types))
        section("Mapa de memoria", format_memory_map(result.memory_map))


def print_diagnostics(diagnostics: list, stream) -> None:
    for diagnostic in diagnostics:
        print(f"[{diagnostic.phase.value}] {diagnostic}", file=stream)


def format_memory_map(memory_map: list) -> str:
    return "\n".join(
        f"{position} = {name} ({type_name})"
        for position, name, type_name in memory_map
    )
