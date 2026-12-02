"""Os três comandos do trabalho final: compilador.py, vm.py e main.py"""

import os
import subprocess
import sys

import pytest

import compilador
import main as integrated
import vm
from minilang.bytecode.artifact import Artifact
from minilang.compiler.common.diagnostics import Phase
from minilang.compiler.compiler import compile_source

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

EXAMPLE = "int x;\nx = 2 + 3 * 4;\nprint(x);\n"

# seção 3.9 do enunciado, com o valor inicial de n em aberto
LOOP = """int n;
bool ativo;
n = %d;
ativo = true;
while (ativo AND (n > 0)) {
    print(n);
    n = n - 1;
}
print(n == 0);
"""


def write(folder, name: str, text: str) -> str:
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return str(path)


# --- compile_source: para na primeira fase com erro ---
def test_valid_source_goes_through_every_phase():
    result = compile_source(EXAMPLE)

    assert result.diagnostics == []
    assert len(result.tokens) == 17
    assert len(result.symbols) == 1
    assert len(result.records) == 5
    assert len(result.artifact.instructions) == 15


def test_lexical_error_blocks_the_parser():
    result = compile_source("print(@);")

    assert [d.phase for d in result.diagnostics] == [Phase.LEXICAL]
    assert result.tokens is not None        # o lexer termina a varredura
    assert result.program is None
    assert result.artifact is None


def test_syntax_error_blocks_the_semantic_analysis():
    result = compile_source("print(2 + );")

    assert [d.phase for d in result.diagnostics] == [Phase.SYNTAX]
    assert result.symbols is None
    assert result.artifact is None


def test_semantic_error_blocks_the_generation():
    result = compile_source("z = y + 1;")

    assert [d.phase for d in result.diagnostics] == [Phase.SEMANTIC, Phase.SEMANTIC]
    assert result.program is not None
    assert result.records is None
    assert result.artifact is None


def test_very_long_expression_becomes_a_diagnostic_instead_of_a_crash():
    result = compile_source("print(1" + " + 1" * 2000 + ");")

    assert [d.message for d in result.diagnostics] == ["expressao longa demais para este compilador"]
    assert result.program is None
    assert result.artifact is None


# --- compilador.py ---
def test_compiler_saves_the_bytecode(tmp_path, capsys):
    source = write(tmp_path, "programa.min", EXAMPLE)
    output = str(tmp_path / "saida.bc")

    assert compilador.main([source, "-o", output]) == 0
    assert capsys.readouterr().out == ""        # compilar nao executa nada

    with open(output, encoding="utf-8") as file:
        artifact = Artifact.from_json(file.read())
    assert artifact.listing().split("\n")[-2:] == ["PRINT", "HALT"]
    assert artifact.memory_types == ["int", "int", "int"]


def test_compiler_uses_the_source_name_when_there_is_no_output_option(tmp_path):
    source = write(tmp_path, "programa.min", EXAMPLE)

    assert compilador.main([source]) == 0
    assert os.path.exists(tmp_path / "programa.bc")


@pytest.mark.parametrize("text, tag", [
    ("print(@);", "[lexica] 1:7"),
    ("print(2 + );", "[sintatica] 1:11"),
    ("print(y);", "[semantica] 1:7"),
])
def test_compiler_does_not_save_bytecode_when_there_is_an_error(tmp_path, capsys, text, tag):
    source = write(tmp_path, "programa.min", text)
    output = str(tmp_path / "saida.bc")

    assert compilador.main([source, "-o", output]) == 1
    assert not os.path.exists(output)
    assert tag in capsys.readouterr().err


def test_compiler_reports_a_missing_file(tmp_path, capsys):
    assert compilador.main([str(tmp_path / "nao_existe.min")]) == 1
    assert "nao foi possivel ler" in capsys.readouterr().err


# --- vm.py ---
def test_vm_runs_saved_bytecode_without_the_source(tmp_path, capsys):
    source = write(tmp_path, "programa.min", EXAMPLE)
    output = str(tmp_path / "programa.bc")
    compilador.main([source, "-o", output])
    os.remove(source)

    assert vm.main([output]) == 0
    assert capsys.readouterr().out == "14\n"


def test_vm_rejects_a_file_that_is_not_bytecode(tmp_path, capsys):
    path = write(tmp_path, "quebrado.bc", "isto nao e bytecode")

    assert vm.main([path]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("[execucao]")


def test_vm_reports_a_missing_file(tmp_path, capsys):
    assert vm.main([str(tmp_path / "nao_existe.bc")]) == 2
    assert "nao foi possivel ler" in capsys.readouterr().err


# --- main.py ---
def test_integrated_command_prints_14_for_the_assignment_example(tmp_path, capsys):
    assert integrated.main([write(tmp_path, "programa.min", EXAMPLE)]) == 0

    captured = capsys.readouterr()
    assert captured.out == "14\n"
    assert captured.err == ""


@pytest.mark.parametrize("start, expected", [(2, "2\n1\ntrue\n"), (1, "1\ntrue\n"), (0, "true\n")])
def test_integrated_command_with_booleans_and_loop(tmp_path, capsys, start, expected):
    assert integrated.main([write(tmp_path, "laco.min", LOOP % start)]) == 0
    assert capsys.readouterr().out == expected


def test_changing_the_source_changes_the_artifact():
    first = compile_source(LOOP % 2).artifact
    second = compile_source(LOOP % 1).artifact

    assert first.to_json() != second.to_json()
    assert len(first.instructions) == len(second.instructions)      # so muda a constante


def test_integrated_command_always_runs_the_current_compilation(tmp_path, capsys):
    source = write(tmp_path, "programa.min", "print(1);")
    integrated.main([source])
    assert capsys.readouterr().out == "1\n"

    write(tmp_path, "programa.min", "print(2);")
    integrated.main([source])
    assert capsys.readouterr().out == "2\n"


def test_compilation_error_blocks_the_vm_even_with_old_bytecode_around(tmp_path, capsys):
    # sobra na pasta um .bc valido de uma compilacao antiga, com o mesmo nome do fonte
    source = write(tmp_path, "programa.min", "print(999);")
    compilador.main([source])
    assert os.path.exists(tmp_path / "programa.bc")

    write(tmp_path, "programa.min", "print(y);")
    assert integrated.main([source]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "[semantica] 1:7" in captured.err


def test_execution_error_keeps_the_output_and_reports_the_position(tmp_path, capsys):
    source = write(tmp_path, "programa.min", "print(1);\nprint(1 / 0);\n")

    assert integrated.main([source]) == 2
    captured = capsys.readouterr()
    assert captured.out == "1\n"
    assert captured.err == "[execucao] 2:9: divisao por zero (instrucao 4)\n"


# --- Inspeção das etapas ---
def test_integrated_command_keeps_the_stages_out_of_the_program_output(tmp_path, capsys):
    assert integrated.main([write(tmp_path, "programa.min", EXAMPLE), "--tudo"]) == 0

    captured = capsys.readouterr()
    assert captured.out == "14\n"
    for title in ["Tokens", "AST", "Tabela de simbolos", "AST anotada", "Representacao intermediaria", "Bytecode",
                  "Tipos da memoria", "Mapa de memoria"]:
        assert f"== {title} ==" in captured.err


def test_inspection_shows_memory_map():
    result = compile_source(EXAMPLE)

    assert result.diagnostics == []
    assert result.memory_map == [
        (0, "s0", "int"),
        (1, "t1", "int"),
        (2, "t2", "int"),
    ]


def test_compiler_shows_only_the_stage_that_was_asked(tmp_path, capsys):
    source = write(tmp_path, "programa.min", EXAMPLE)
    compilador.main([source, "--ri"])

    output = capsys.readouterr().out
    assert "t1 = 3 * 4" in output
    assert "== Tokens ==" not in output
    assert "== Bytecode ==" not in output


def test_stages_after_an_error_are_not_shown(tmp_path, capsys):
    source = write(tmp_path, "programa.min", "int x;\nx = true;\n")
    compilador.main([source, "--tudo"])

    output = capsys.readouterr().out
    assert "== AST anotada ==" in output        # o semantico rodou, entao da pra ver ate aqui
    assert "== Representacao intermediaria ==" not in output
    assert "== Bytecode ==" not in output


# --- A linha de comando de verdade ---
def command(*arguments):
    return subprocess.run([sys.executable, *arguments], capture_output=True, text=True, cwd=ROOT)


def test_the_three_commands_from_the_command_line(tmp_path):
    source = write(tmp_path, "programa.min", EXAMPLE)
    bytecode = str(tmp_path / "programa.bc")

    compiled = command("compilador.py", source, "-o", bytecode)
    assert (compiled.returncode, compiled.stdout) == (0, "")

    executed = command("vm.py", bytecode)
    assert (executed.returncode, executed.stdout) == (0, "14\n")

    both = command("main.py", source)
    assert (both.returncode, both.stdout, both.stderr) == (0, "14\n", "")


def test_vm_command_does_not_load_the_compiler():
    code = "import sys, vm; print(any(name.startswith('minilang.compiler') for name in sys.modules))"
    assert command("-c", code).stdout.strip() == "False"


def test_integrated_command_trace_goes_to_stderr_without_changing_output(tmp_path, capsys):
    source = write(tmp_path, "programa.min", "print(2 + 3);")

    assert integrated.main([source, "--trace"]) == 0

    captured = capsys.readouterr()
    assert captured.out == "5\n"
    assert "[trace] PC=0 | PUSH_INT 2 | pilha=[]" in captured.err
    assert "[trace] PC=" in captured.err
    assert "HALT" in captured.err


def test_vm_trace_goes_to_stderr_without_changing_output(tmp_path, capsys):
    source = write(tmp_path, "programa.min", "print(2 + 3);")
    bytecode = str(tmp_path / "programa.bc")
    assert compilador.main([source, "-o", bytecode]) == 0

    assert vm.main([bytecode, "--trace"]) == 0

    captured = capsys.readouterr()
    assert captured.out == "5\n"
    assert "[trace] PC=0 | PUSH_INT 2 | pilha=[]" in captured.err
    assert "HALT" in captured.err
