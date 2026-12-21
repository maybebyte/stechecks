"""Check note openings and counts together through the installed Vale CLI."""

import json
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Final, TypeVar

import pytest

from tests.support import FORMATS, VIAS, Expected, Via, assert_alerts, make_tree, run_vale

COMMAND: Final = "STE.NoteCommands"
LENGTH: Final = "STE.SentenceLength"
PARAGRAPH: Final = "STEDescription.ParagraphLength"
SETUP: Final = (
    "Do not restart the service until the administrator confirms that the backup contains "
    "all the records from the previous production database."
)
LABELS: Final = tuple("".join(case) + ":" for case in product("Nn", "Oo", "Tt", "Ee"))
pytestmark = [
    pytest.mark.parametrize("mode", ["descriptive", "procedural"]),
    pytest.mark.parametrize("ext", FORMATS),
    pytest.mark.parametrize("via", VIAS),
]


def words(count: int) -> str:
    return " ".join(["item"] * count)


T = TypeVar("T")


def check_action(entry: dict[str, T]) -> dict[str, T]:
    if "Check" in entry:
        assert entry["Action"] == {"Name": "", "Params": None}
        assert not entry["Suggestions"]
    return entry


@dataclass(frozen=True, slots=True)
class Passage:
    config: Path
    ext: str
    via: Via
    limit: int

    def check(
        self,
        source: str,
        expected: list[Expected],
        counts: list[tuple[int, int, int]],
        settings: str = "",
    ) -> None:
        config = self.config
        if settings:
            config = config.with_name("override.ini")
            base = self.config.read_text(encoding="utf-8")
            if f"{LENGTH}[max]" in settings:
                base = base.replace(f"{LENGTH}[max] = 20\n", "")
            _ = config.write_text(base + settings, encoding="utf-8")
        run = run_vale(config, source, self.ext, via=self.via, cwd=config.parent)
        assert (run.exit_code, run.stderr) == (0, "")
        assert_alerts(run, expected)
        assert (json.loads(run.stdout, object_hook=check_action) != {}) == bool(expected)
        estimates = sorted((a.line, a.message) for a in run.alerts if a.check == LENGTH)
        assert estimates == sorted(
            (line, f"Sentence length estimate: {n} words, limit {limit}. Split this sentence.")
            for line, n, limit in counts
        )


@pytest.fixture
def passage(tmp_path: Path, mode: str, ext: str, via: Via) -> Passage:
    rules = ("STE/NoteCommands.yml", "STE/SentenceLength.yml", "STEDescription/ParagraphLength.yml")
    tree = make_tree(tmp_path, rules=rules)
    return Passage(tree.config(mode), ext, via, 20 if mode == "procedural" else 25)


@pytest.mark.parametrize("count", [20, 21, 25, 26])
def test_label_case_never_changes_the_note_limit(passage: Passage, count: int) -> None:
    paragraphs: list[str] = []
    expected: list[Expected] = []
    counts: list[tuple[int, int, int]] = []
    command = SETUP if count == 21 else f"Do not delete {words(count - 3)}."
    for label in LABELS:
        for body in (command, f"The log contains {words(count - 3)}."):
            line = 2 * len(paragraphs) + 1
            paragraphs.append(f"{label} {body}")
            if body == command:
                expected.append((COMMAND, line, 1, 12, "suggestion"))
            if count == 26:
                expected.append((LENGTH, line, 7, 6 + len(body), "suggestion"))
                counts.append((line, 26, 25))
    passage.check("\n\n".join(paragraphs), expected, counts)


def test_direct_openings_end_at_unicode_word_boundaries(passage: Passage) -> None:
    source = (
        "NOTE: Do notα and notβ share a namespace?\n\n"
        "NOTE: Make sure that界 is defined.\n\n"
        "NOTE: You must٢.\n\n"
        "NOTE: Do not\u0301.\n\n"
        "NOTE: You must‿wait.\n\n"
        "NOTE: Make sure that\u200dname exists.\n\n"
        "NOTE: Do not—under any circumstances—retry.\n\n"
        "NOTE: Make sure that, if needed, logs persist.\n\n"
        "NOTE: You must"
    )
    passage.check(
        source,
        [
            (COMMAND, 13, 1, 12, "suggestion"),
            (COMMAND, 15, 1, 20, "suggestion"),
            (COMMAND, 17, 1, 14, "suggestion"),
        ],
        [],
    )


def test_object_required_for_new_openings(passage: Passage) -> None:
    source = (
        "NOTE: Restart the service.\n\nNOTE: Restart time varies.\n\nNOTE: Restart now.\n\n"
        "NOTE: Check the logs.\n\nNOTE: Check results vary.\n\n"
        "NOTE: Remove the file.\n\nNOTE: Remove marks fade.\n\n"
        "NOTE: Restart the.\n\nNOTE: Check the\n\nNOTE: Remove the ...\n\n"
        "NOTE: Restart the worker.\n\nNOTE: Restart settings differ.\n\n"
        "NOTE: Check the valve.\n\nNOTE: Check valves prevent backflow.\n\n"
        "NOTE: Remove the cover.\n\nNOTE: Remove is a menu option."
    )
    passage.check(
        source,
        [
            (COMMAND, line, 1, end, "suggestion")
            for line, end in [(1, 17), (7, 15), (11, 16), (21, 17), (25, 15), (29, 16)]
        ],
        [],
    )


def test_save_and_close_require_objects_and_respect_opt_out(passage: Passage) -> None:
    source = (
        "NOTE: Save the file.\n\n"
        "Note: Close the valve.\n\n"
        "NOTE: Save time by using presets.\n\n"
        "NOTE: Close the.\n\n"
        "NOTE: The valve is closed."
    )
    passage.check(
        source,
        [(COMMAND, 1, 1, 14, "suggestion"), (COMMAND, 3, 1, 15, "suggestion")],
        [],
    )
    passage.check(source, [], [], f"{COMMAND} = NO\n")


def test_only_initial_literal_label_changes_the_limit(passage: Passage) -> None:
    source = (
        f"  nOte:Do not {words(23)}.\n\nnote:  You must wait.\n\n"
        f"Note Make sure that {words(22)}.\n\nÉté. NOTE: Do not {words(23)}.\n\n"
        f"Note: NOTE: Do not {words(23)}.\n\n\u00a0Note:\u00a0Restart the {words(24)}."
    )
    lines = source.splitlines()
    passage.check(
        source,
        [
            (COMMAND, 1, 3, 13, "suggestion"),
            (COMMAND, 3, 1, 15, "suggestion"),
            (LENGTH, 5, 1, len(lines[4]), "suggestion"),
            (LENGTH, 7, 6, len(lines[6]), "suggestion"),
            (LENGTH, 9, 7, len(lines[8]), "suggestion"),
            (COMMAND, 11, 2, 18, "suggestion"),
            (LENGTH, 11, 8, len(lines[10]), "suggestion"),
        ],
        [(5, 26, passage.limit), (7, 26, passage.limit), (9, 26, 25), (11, 26, 25)],
    )


@pytest.mark.parametrize(("ordinary", "note"), [(22, 24), (24, 22)])
def test_limits_apply_to_each_sentence_and_parenthesis_until_reset(
    passage: Passage, ordinary: int, note: int
) -> None:
    prefix = f"Note: État {words(note - 1)}. "
    long = f"{words(note + 1)}."
    inner = words(note + 1)
    after = f"{words(ordinary + 1)}."
    source = f"{prefix}{long} See ({words(note)}). Read ({inner}).\n\n{words(ordinary)}.\n\n{after}"
    start = source.index(f"({inner})") + 2
    passage.check(
        source,
        [
            (LENGTH, 1, len(prefix) + 1, len(prefix + long), "suggestion"),
            (LENGTH, 1, start, start + len(inner) - 1, "suggestion"),
            (LENGTH, 5, 1, len(after), "suggestion"),
        ],
        [(1, note + 1, note), (1, note + 1, note), (5, ordinary + 1, ordinary)],
        f"{LENGTH}[max] = {ordinary}\n{LENGTH}[note_max] = {note}\n",
    )


@pytest.mark.parametrize("disabled", [COMMAND, LENGTH])
def test_independent_switches(passage: Passage, disabled: str) -> None:
    source = f"Note: Restart the service {words(23)}."
    if disabled == LENGTH:
        expected: list[Expected] = [(COMMAND, 1, 1, 17, "suggestion")]
        counts: list[tuple[int, int, int]] = []
    else:
        expected = [(LENGTH, 1, 7, len(source), "suggestion")]
        counts = [(1, 26, 25)]
    passage.check(source, expected, counts, f"{disabled} = NO\n")


def test_items_keep_length_scope_only(passage: Passage) -> None:
    last = f"- nOte: Do not {words(24)}."
    source = f"- Note: {SETUP}\n\n{last}"
    passage.check(source, [(LENGTH, 3, 9, len(last), "suggestion")], [(3, 26, 25)])


def test_note_paragraph_limit(passage: Passage, mode: str) -> None:
    six = "Note: " + "Ready. " * 5 + "Done."
    seven = six + " Saved."
    expected: list[Expected] = []
    if mode == "descriptive":
        expected.append((PARAGRAPH, 3, 1, len(seven), "suggestion"))
    passage.check(f"{six}\n\n{seven}", expected, [])


def test_markdown_protections_are_format_specific(passage: Passage, ext: str) -> None:
    inline = f"`{words(26)}`"
    link = f"[guide]({words(26).replace(' ', '/')})"
    source = f"```\n\nNOTE: Restart the service.\n\n```\n\n{inline}\n\n{link}"
    if ext == ".md":
        passage.check(source, [], [])
    else:
        passage.check(
            source,
            [
                (COMMAND, 3, 1, 17, "suggestion"),
                (LENGTH, 7, 1, len(inline), "suggestion"),
                (LENGTH, 9, 9, len(link) - 1, "suggestion"),
            ],
            [(7, 26, passage.limit), (9, 26, passage.limit)],
        )
