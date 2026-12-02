"""Roda cada programa de examples/ pelo comando integrado e confere com o resultado esperado"""

import json
import os

import pytest

import compilador
import main as integrated
import vm

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXAMPLES = os.path.join(ROOT, "examples")
EVIDENCE = os.path.join(ROOT, "evidencias")

# programa -> o que ele imprime, uma linha por print
VALID = {
    "validos/exemplo_enunciado.min": "14",
    "validos/expressoes.min": "14 20 5 -3 true false true true 0 false true false false true false",
    "validos/fatorial.min": "1 2 6 24 120 720",
    "validos/fibonacci.min": "0 1 1 2 3 5 8 13 21 34",
    "validos/primos.min": "2 3 5 7 11 13 17 19 23 29",
    "validos/mdc.min": "6 true",
    "validos/escopos.min": "7 true 7 1 1",
    "validos/extensoes.min": "0 0 1 2 3 4",
    "validos/booleanos_e_laco.min": "2 1 true",
    "fronteira/vazio.min": "",
    "fronteira/blocos_vazios.min": "",
    "fronteira/formatacao.min": "3 true",
    "fronteira/limites.min": "2147483647 -2147483648 49 3 -3 -3 3",
    
}

# programa -> (fase, posicoes dos diagnosticos, o que sai antes de parar)
INVALID = {
    "invalidos/lexico.min": ("lexica", ["2:6", "4:1", "4:3"], ""),
    "invalidos/sintatico.min": ("sintatica", ["3:11"], ""),
    "invalidos/semantico.min": ("semantica", ["8:20", "9:5", "11:7", "12:5"], ""),
    "invalidos/execucao.min": ("execucao", ["6:12"], "0"),
}

EXIT_STATUS = {"lexica": 1, "sintatica": 1, "semantica": 1, "execucao": 2}


def path_of(example: str) -> str:
    return os.path.join(EXAMPLES, *example.split("/"))


def lines(text: str) -> str:
    """ "1 2 3" vira o que o programa escreve: um valor por linha"""
    return "".join(value + "\n" for value in text.split())


def read(*parts) -> str:
    with open(os.path.join(*parts), encoding="utf-8") as file:
        return file.read()


@pytest.mark.parametrize("example", VALID)
def test_valid_example(example, capsys):
    status = integrated.main([path_of(example)])
    captured = capsys.readouterr()

    assert captured.err == ""
    assert status == 0
    assert captured.out == lines(VALID[example])


@pytest.mark.parametrize("example", INVALID)
def test_invalid_example(example, capsys):
    phase, positions, printed = INVALID[example]

    status = integrated.main([path_of(example)])
    captured = capsys.readouterr()
    reported = captured.err.splitlines()

    assert len(reported) == len(positions), captured.err
    for line, position in zip(reported, positions):
        assert line.startswith(f"[{phase}] {position}: "), line
    assert status == EXIT_STATUS[phase]
    assert captured.out == lines(printed)


def test_every_example_file_is_in_one_of_the_tables():
    for folder in ["validos", "fronteira", "invalidos"]:
        for name in os.listdir(os.path.join(EXAMPLES, folder)):
            assert f"{folder}/{name}" in VALID or f"{folder}/{name}" in INVALID, f"{name} nao tem resultado esperado"


def test_the_format_example_really_has_crlf_and_tab():
    with open(path_of("fronteira/formatacao.min"), "rb") as file:
        content = file.read()

    assert b"\r\n" in content
    assert b"\t" in content


# --- evidencias/: etapas, bytecode e saida de uma mesma compilacao do exemplo do enunciado ---
#     python compilador.py examples/validos/exemplo_enunciado.min -o evidencias/programa.bc --tudo > evidencias/etapas.txt
#     python vm.py evidencias/programa.bc > evidencias/saida.txt
def test_saved_evidence_matches_a_new_compilation(tmp_path, capsys):
    output = str(tmp_path / "programa.bc")

    assert compilador.main([path_of("validos/exemplo_enunciado.min"), "-o", output, "--tudo"]) == 0

    assert capsys.readouterr().out == read(EVIDENCE, "etapas.txt")
    assert read(output) == read(EVIDENCE, "programa.bc")


def test_saved_output_matches_running_the_saved_bytecode(capsys):
    assert vm.main([os.path.join(EVIDENCE, "programa.bc")]) == 0
    assert capsys.readouterr().out == read(EVIDENCE, "saida.txt")

def test_booleanos_e_laco_compiles_with_different_initial_values(tmp_path):
    source = path_of("validos/booleanos_e_laco.min")

    source_n2 = tmp_path / "booleanos_n2.min"
    source_n1 = tmp_path / "booleanos_n1.min"

    content = read(source)
    source_n2.write_text(content, encoding="utf-8")
    source_n1.write_text(content.replace("n = 2;", "n = 1;"), encoding="utf-8")

    bytecode_n2 = tmp_path / "booleanos_n2.bc"
    bytecode_n1 = tmp_path / "booleanos_n1.bc"

    assert compilador.main([str(source_n2), "-o", str(bytecode_n2)]) == 0
    assert compilador.main([str(source_n1), "-o", str(bytecode_n1)]) == 0

    with open(bytecode_n2, encoding="utf-8") as file:
        artifact_n2 = json.load(file)

    with open(bytecode_n1, encoding="utf-8") as file:
        artifact_n1 = json.load(file)

    instructions_n2 = artifact_n2["instructions"]
    instructions_n1 = artifact_n1["instructions"]

    assert len(instructions_n2) == len(instructions_n1)
    assert instructions_n2[4] == {"op": "PUSH_INT", "arg": 2}
    assert instructions_n1[4] == {"op": "PUSH_INT", "arg": 1}

    instructions_n2[4] = instructions_n1[4]
    assert instructions_n2 == instructions_n1

    assert artifact_n2["memory_types"] == artifact_n1["memory_types"]
    assert artifact_n2["source_map"] == artifact_n1["source_map"]