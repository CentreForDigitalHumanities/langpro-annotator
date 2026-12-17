import pytest

from problem.management.commands.import_ccg_parses import (
    Command,
    extract_sentence_id,
    extract_parse,
)
from problem.models import Sentence


@pytest.fixture
def command():
    return Command()


@pytest.fixture
def write_prolog_file(tmp_path):
    def _write(content: str, name: str = "sample_boxer.pl") -> str:
        path = tmp_path / name
        path.write_text(content, encoding="utf-8")
        return str(path)

    return _write


def test_extract_sentence_id_single_line():
    assert extract_sentence_id("ccg(12, lex(dog, n)).") == 12

def test_extract_sentence_id_multiline_head():
    assert extract_sentence_id("ccg(7,") == 7

def test_extract_parse_single_line():
    assert extract_parse("ccg(12, lex(dog, n)).") == "lex(dog, n)"

def test_extract_parse_multiline_head():
    assert extract_parse("ccg(12,") == ""


def test_single_line_block(command, write_prolog_file):
    path = write_prolog_file("ccg(1, lex(dog, n)).\n\n")
    blocks = list(command.iter_parse_blocks(path))
    assert blocks == [(1, "lex(dog, n)\n")]


def test_multiline_block(command, write_prolog_file):
    path = write_prolog_file("ccg(12,\n    lex(dog, n)\n).\n")
    blocks = list(command.iter_parse_blocks(path))
    assert blocks == [(12, "lex(dog, n)\n")]


def test_multiline_block_with_nested_term(command, write_prolog_file):
    path = write_prolog_file(
        "ccg(5,\n    ba(lex(the, det),\n       lex(dog, n))).\n\n"
    )
    blocks = list(command.iter_parse_blocks(path))
    assert blocks == [(5, "ba(lex(the, det),\nlex(dog, n))\n")]


def test_single_line_nested_term_has_balanced_brackets(command, write_prolog_file):
    path = write_prolog_file("ccg(7, ba(lex(a, det), lex(dog, n))).\n\n")
    blocks = list(command.iter_parse_blocks(path))
    assert blocks == [(7, "ba(lex(a, det), lex(dog, n))\n")]
    assert blocks[0][1].count("(") == blocks[0][1].count(")")

def test_invalid_ccg_line_is_skipped(command, write_prolog_file):
    path = write_prolog_file(
        "ccg(nope).\nlex(orphan, x).\n\nccg(9, lex(ok, v)).\n\n"
    )
    blocks = list(command.iter_parse_blocks(path))
    assert [sid for sid, _ in blocks] == [9]


def test_lines_before_first_ccg_head_are_ignored(command, write_prolog_file):
    path = write_prolog_file(":- op(601, xfx, (/)).\n\nccg(4, lex(ok, v)).\n\n")
    [(sentence_id, _)] = list(command.iter_parse_blocks(path))
    assert sentence_id == 4


def test_empty_file_yields_nothing(command, write_prolog_file):
    path = write_prolog_file("")
    assert list(command.iter_parse_blocks(path)) == []


def test_whitespace_around_lines_is_stripped(command, write_prolog_file):
    path = write_prolog_file(
        "ccg(6,\n    ba(lex(a, det), lex(dog, n))   \n).\n"
    )
    [(_, parse_string)] = list(command.iter_parse_blocks(path))
    assert parse_string == "ba(lex(a, det), lex(dog, n))\n"


# attach_parse_to_sentence


@pytest.mark.django_db
def test_attach_parse_to_existing_sentence(command):
    sentence = Sentence.objects.create(text="A dog barks.")
    command.attach_parse_to_sentence(sentence.pk, "lex(dog, n)\n", "dummy.pl")
    sentence.refresh_from_db()
    assert sentence.ccg_parse == "lex(dog, n)\n"


@pytest.mark.django_db
def test_attach_parse_to_unknown_sentence_does_not_raise(command):
    command.attach_parse_to_sentence(999999, "lex(dog, n)\n", "dummy.pl")
    assert not Sentence.objects.filter(pk=999999).exists()


# handle (end to end)


@pytest.mark.django_db
def test_handle_imports_boxer_files_only(command, tmp_path):
    sentence = Sentence.objects.create(text="The dog barks.")
    (tmp_path / "data_boxer.pl").write_text(
        f"ccg({sentence.pk}, ba(lex(the, det), lex(dog, n))).\n\n", encoding="utf-8"
    )
    (tmp_path / "notes.txt").write_text("% not a Prolog file\n", encoding="utf-8")

    command.handle(ccg_parses_path=str(tmp_path))

    sentence.refresh_from_db()
    assert sentence.ccg_parse == "ba(lex(the, det), lex(dog, n))\n"


@pytest.mark.django_db
def test_handle_with_no_boxer_files_does_not_raise(command, tmp_path):
    (tmp_path / "notes.txt").write_text("% nothing here\n", encoding="utf-8")
    command.handle(ccg_parses_path=str(tmp_path))
