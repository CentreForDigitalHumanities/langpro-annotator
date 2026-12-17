import os
import re
from collections.abc import Iterator

from django.core.management.base import BaseCommand
from tqdm import tqdm

from problem.models import Sentence

CCG_SENTENCE_ID = re.compile(r"ccg\((\d+)")
CCG_FIRST_ARG = re.compile(r"^\d+\s*,?\s*")


class SentenceExtractionError(Exception):
    """Raised when a sentence ID cannot be extracted from a Prolog line."""


class Command(BaseCommand):
    help = """
    Import CCG parses from Prolog files and save them to individual Sentences.

    The script expects a path to a directory containing Prolog files whose
    names ends in `_boxer.pl`
    """

    def add_arguments(self, parser):
        parser.add_argument(
            "--path",
            "-p",
            dest="ccg_parses_path",
            type=str,
            required=True,
            help="Path to the directory with Prolog files whose name ends in '_boxer.pl'.",
        )

    def handle(self, *args, **options):
        prolog_file_names = sorted(
            os.path.join(options["ccg_parses_path"], file_name)
            for file_name in os.listdir(options["ccg_parses_path"])
            if file_name.endswith("_boxer.pl")
        )

        if not prolog_file_names:
            self.stdout.write(
                self.style.WARNING(
                    f"No Prolog files found in {options['ccg_parses_path']}."
                )
            )
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"Found {len(prolog_file_names)} Prolog files in {options['ccg_parses_path']}. Proceeding with import..."
            )
        )

        for prolog_path in prolog_file_names:
            self.import_ccg_parses_from_file(prolog_path)

    def import_ccg_parses_from_file(self, prolog_path: str):
        for sentence_id, parse_string in self.iter_parse_blocks(prolog_path):
            self.attach_parse_to_sentence(sentence_id, parse_string, prolog_path)

    def iter_parse_blocks(self, prolog_path: str) -> Iterator[tuple[int, str]]:
        """
        Yield (sentence_id, parse_string) for each ccg(...) block in the file.

        The parse string only contains the second 'argument' to ccg().

        E.g. a block like:
            ccg(12,
                foo(bar)).

        yields (12, "foo(bar)").
        """
        sentence_id: int | None = None
        lines: list[str] = []

        def flush() -> tuple[int, str] | None:
            nonlocal sentence_id, lines
            if sentence_id is not None and lines:
                parse = "".join(lines).strip().removesuffix(").")
                block = (sentence_id, parse + "\n")
            else:
                block = None
            sentence_id = None
            lines = []
            return block

        with open(prolog_path, "r", encoding="utf-8") as file:
            for line_no, raw_line in enumerate(
                tqdm(file, desc=f"Reading {prolog_path}"), start=1
            ):
                line = raw_line.strip()

                if not line or line.startswith("ccg("):
                    # Block boundary: flush whatever was accumulated so far.
                    block = flush()
                    if block:
                        yield block

                if line.startswith("ccg("):
                    try:
                        sentence_id = extract_sentence_id(line)
                        head = extract_parse(line)
                        lines = [head + "\n"] if head else []
                    except SentenceExtractionError:
                        self.stdout.write(
                            self.style.WARNING(
                                f"Could not extract sentence ID from line {line_no} in {prolog_path}. Skipping this line."
                            )
                        )
                elif line and sentence_id is not None:
                    if line != ").":
                        lines.append(line + "\n")

        block = flush()
        if block:
            yield block

    def attach_parse_to_sentence(
        self, sentence_id: int, parse_string: str
    ):
        """
        Attach the CCG parse string to the corresponding Sentence object in the database.

        Warns and skips if no Sentence with the given ID exists.
        """
        try:
            sentence = Sentence.objects.get(id=sentence_id)
        except Sentence.DoesNotExist:
            self.stdout.write(
                self.style.WARNING(
                    f"No Sentence found with ID {sentence_id}. Parse not attached."
                )
            )
            return
        sentence.ccg_parse = parse_string
        sentence.save()


def extract_parse(line: str) -> str:
    """
    Remove 'ccg(', the first argument (the sentence ID) and a trailing ').'
    from a ccg(...) head line.

    'ccg(12, foo(bar)).' becomes 'foo(bar)'; a multi-line head like 'ccg(12,'
    becomes ''.
    """
    body = line.removeprefix("ccg(")
    body = CCG_FIRST_ARG.sub("", body)
    return body.removesuffix(").")


def extract_sentence_id(line: str) -> int:
    """
    Extract the sentence ID from a Prolog line starting with 'ccg('.

    Raises SentenceExtractionError if the line does not contain a valid sentence ID.
    """
    match = CCG_SENTENCE_ID.match(line)
    if match:
        return int(match.group(1))
    raise SentenceExtractionError()
