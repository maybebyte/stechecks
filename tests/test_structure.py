"""Exercise only the structural checks through the installed Vale CLI."""

from pathlib import Path

import pytest

from tests.support import FORMATS, VIAS, Expected, Via, assert_alerts, make_tree, run_vale

RULES = ("STE/ListItems.yml", "STE/NoteCommands.yml", "STE/ComplexVerb.yml")
LIST = "STE.ListItems"
NOTE = "STE.NoteCommands"
VERB = "STE.ComplexVerb"


def check(
    root: Path,
    text: str,
    expected: list[Expected],
    ext: str = ".md",
    via: Via = "stdin",
    mode: str = "descriptive",
) -> None:
    tree = make_tree(root, rules=RULES)
    run = run_vale(tree.config(mode), text, ext, via=via, cwd=root)
    assert run.exit_code == 0 and not run.stderr, run
    assert_alerts(run, expected)
    for alert in run.alerts:
        assert alert.check in alert.message
        assert "review" in alert.message.lower()


@pytest.mark.parametrize("via", VIAS)
def test_parsed_items_report_each_defect_but_not_missing_final_period(
    tmp_path: Path, via: Via
) -> None:
    text = "- check logs,\n- Last item\n\n1. read logs\n2. More café,\n"
    check(
        tmp_path,
        text,
        [
            (LIST, 1, 3, 7, "suggestion"),
            (LIST, 1, 13, 13, "suggestion"),
            (LIST, 4, 4, 7, "suggestion"),
            (LIST, 5, 13, 13, "suggestion"),
        ],
        via=via,
    )


def test_only_plain_word_starts_in_markdown_lists(tmp_path: Path) -> None:
    text = (
        "ordinary prose,\n\n```md\n- inside fence,\n```\n\n"
        "- `run` this command,\n- config_key value,\n- check2 files,\n"
        "- https://example.org more,\n- load.conf here,\n- lower-case label,\n"
        "- parseConfig now,\n- Ready now;\n- done\n- Last item\n"
    )
    check(tmp_path, text, [])


def test_text_bullets_are_not_markdown(tmp_path: Path) -> None:
    check(tmp_path, "- check logs,\n- Next item\n", [], ".txt")


@pytest.mark.parametrize("ext", FORMATS)
@pytest.mark.parametrize("via", VIAS)
def test_only_command_openers_at_paragraph_start(tmp_path: Path, ext: str, via: Via) -> None:
    text = (
        "NOTE: Do not restart.\n\nnote: MAKE sure THAT logs exist.\n\nNoTe: you MUST wait.\n\n"
        "NOTE: The service stopped.\n\nNOTE: Restart now.\n\nNOTE: Do nothing.\n\n"
        "Earlier. NOTE: Do not stop.\nNOTE: You must wait.\n\nNOTE: Make sure it works."
    )
    check(
        tmp_path,
        text,
        [
            (NOTE, 1, 1, 12, "suggestion"),
            (NOTE, 3, 1, 20, "suggestion"),
            (NOTE, 5, 1, 14, "suggestion"),
        ],
        ext,
        via,
    )


@pytest.mark.parametrize("ext", FORMATS)
@pytest.mark.parametrize("via", VIAS)
def test_adjacent_perfect_and_progressive(tmp_path: Path, ext: str, via: Via) -> None:
    check(
        tmp_path,
        "We have updated the file. We are installing the patch.",
        [(VERB, 1, 4, 15, "suggestion"), (VERB, 1, 30, 43, "suggestion")],
        ext,
        via,
        "procedural",
    )


@pytest.mark.parametrize("ext", FORMATS)
def test_nouns_possession_past_passive_and_separated_verbs(tmp_path: Path, ext: str) -> None:
    check(
        tmp_path,
        (
            "The cooling fan stopped. We have a file. We updated the file. "
            "The patch was installed by Sam. We have already updated it. "
            "We are now installing it. These are cooling fans. We have running water."
        ),
        [],
        ext,
    )


def test_markdown_code_is_not_prose(tmp_path: Path) -> None:
    check(tmp_path, "`We have updated the file.`\n\n```\nNOTE: Do not restart.\n```", [])


def test_action_forms_and_multiple_constructions_in_one_sentence(tmp_path: Path) -> None:
    check(
        tmp_path,
        (
            "We have updated it and are installing it.\n\n"
            "He has changed it. We had restarted it. We have installed it. We have run it.\n\n"
            "I am updating it. He is changing it. We are restarting it. "
            "I was installing it. We were running it."
        ),
        [
            (VERB, 1, 4, 15, "suggestion"),
            (VERB, 1, 24, 37, "suggestion"),
            (VERB, 3, 4, 14, "suggestion"),
            (VERB, 3, 23, 35, "suggestion"),
            (VERB, 3, 44, 57, "suggestion"),
            (VERB, 3, 66, 73, "suggestion"),
            (VERB, 5, 3, 13, "suggestion"),
            (VERB, 5, 22, 32, "suggestion"),
            (VERB, 5, 41, 54, "suggestion"),
            (VERB, 5, 62, 75, "suggestion"),
            (VERB, 5, 84, 95, "suggestion"),
        ],
    )


@pytest.mark.parametrize("ext", FORMATS)
@pytest.mark.parametrize("via", VIAS)
def test_expire_copy_and_cause_forms(tmp_path: Path, ext: str, via: Via) -> None:
    check(
        tmp_path,
        (
            "The token has expired. We are copying the logs. A bad key had caused it.\n\n"
            "Sessions were expiring. I have copied it. It is causing errors. They have expired."
        ),
        [
            (VERB, 1, 11, 21, "suggestion"),
            (VERB, 1, 27, 37, "suggestion"),
            (VERB, 1, 59, 68, "suggestion"),
            (VERB, 3, 10, 22, "suggestion"),
            (VERB, 3, 27, 37, "suggestion"),
            (VERB, 3, 46, 55, "suggestion"),
            (VERB, 3, 70, 81, "suggestion"),
        ],
        ext,
        via,
    )


@pytest.mark.parametrize("ext", FORMATS)
def test_expire_copy_and_cause_passives_and_crossed_pairs(tmp_path: Path, ext: str) -> None:
    check(
        tmp_path,
        (
            "The file was copied by Ana. The delay is caused by load. Those keys were expired. "
            "We have copying rights. They have causing factors. The key expired. We copied it. "
            "It has copies. We have already copied it."
        ),
        [],
        ext,
    )


def test_untested_actions_and_crossed_pairings_are_out_of_scope(tmp_path: Path) -> None:
    check(tmp_path, "We have saved it. We are checking it. We have running shoes. It is run.", [])
