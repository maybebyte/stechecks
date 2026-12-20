"""Exercise only the two shipped counters, through real Vale JSON."""

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Final

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.support import (
    FORMATS,
    VIAS,
    Expected,
    StyleTree,
    ValeRun,
    Via,
    assert_alerts,
    make_tree,
    run_vale,
)

RULES: Final = ("STE/SentenceLength.yml", "STEDescription/ParagraphLength.yml")
SENTENCE: Final = "STE.SentenceLength"
PARAGRAPH: Final = "STEDescription.ParagraphLength"
LIMITS: Final = {"procedural": 20, "descriptive": 25}
VOCAB: Final = "check all local files before the next build starts and save results".split()


def words(n: int) -> str:
    return " ".join((VOCAB * 3)[:n])


def hit(source: str, column: int = 1, line: int = 1) -> Expected:
    return SENTENCE, line, column, column + len(source) - 1, "suggestion"


@pytest.fixture
def tree(tmp_path: Path) -> StyleTree:
    return make_tree(tmp_path, rules=RULES)


def lint(config: Path, source: str, ext: str, *, via: Via = "stdin") -> ValeRun:
    run = run_vale(config, source, ext, via=via, cwd=config.parent)
    assert (run.exit_code, run.stderr) == (0, ""), run.stdout
    return run


def estimate(run: ValeRun, count: int, limit: int) -> None:
    (alert,) = run.alerts
    message = alert.message.lower()
    assert "estimate" in message and "split" in message
    assert f": {count} " in message and f"limit {limit}." in message


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize("ext", FORMATS)
@pytest.mark.parametrize("mode", LIMITS)
def test_limit_and_unicode_fragment(tree: StyleTree, mode: str, ext: str, via: Via) -> None:
    limit = LIMITS[mode]
    prefix = f"Été? {words(limit)}! "
    fragment = f"café {words(limit)}"
    run = lint(tree.config(mode), prefix + fragment, ext, via=via)
    assert_alerts(run, [hit(fragment, len(prefix) + 1)])
    assert run.alerts[0].match == fragment
    estimate(run, limit + 1, limit)


@pytest.mark.parametrize("ext", FORMATS)
@pytest.mark.parametrize("mode", LIMITS)
def test_note_limit_ends_at_blank_line(tree: StyleTree, mode: str, ext: str) -> None:
    long = words(26) + "."
    first = f"NOTE: {words(21)}. {words(25)}. "
    after = words(21) + "."
    run = lint(tree.config(mode), f"{first}{long}\n\n{after}", ext)
    expected = [hit(long, len(first) + 1)]
    if LIMITS[mode] < 21:
        expected.append(hit(after, line=3))
    assert_alerts(run, expected)
    assert "limit 25." in run.alerts[0].message


@pytest.mark.parametrize("ext", FORMATS)
@pytest.mark.parametrize(
    ("group", "size"),
    [
        ("4.75", 1),
        ('"now? yes. later"', 1),
        ("“café! again”", 1),
        ("(pause. then wait)", 1),
        ("J. R. West", 3),
        ("e.g. i.e. U.S.A. logs", 4),
        ("No. 42", 1),
        ("config_loader.py X82", 2),
        ("agent's user’s read-only", 3),
        ("choices: both", 2),
        ("*", 0),
        ("3 ms 2 s 5 min 8 h 3 mm 4 cm 8 m 6 km 4 g 3 kg", 10),
        ("2 °C 7 °F 5 % 9 KB 2 MB 8 GB 9 a.m. 5 p.m.", 8),
    ],
)
def test_count_at_and_above_threshold(tree: StyleTree, group: str, size: int, ext: str) -> None:
    short = f"Read {group} {words(19 - size)}."
    long = "Now " + short
    run = lint(tree.config("procedural"), f"{short}\n\n{long}", ext)
    assert_alerts(run, [hit(long, line=3)])
    estimate(run, 21, 20)


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize("ext", FORMATS)
@pytest.mark.parametrize("mode", LIMITS)
def test_reset_without_a_paragraph_rule(tmp_path: Path, mode: str, ext: str, via: Via) -> None:
    config = make_tree(tmp_path, rules=("STE/SentenceLength.yml",)).config(mode)
    limit = LIMITS[mode]
    after = words(limit + 1) + "."
    source = f"{words(limit)}.\n\n  Note: {words(25)}.\n\n{after}"
    run = lint(config, source, ext, via=via)
    assert_alerts(run, [hit(after, line=5)])
    estimate(run, limit + 1, limit)


@pytest.mark.parametrize("ext", FORMATS)
def test_parenthetical_and_outer_are_independent(tree: StyleTree, ext: str) -> None:
    inner = words(21)
    outer = f"Écho ({inner}) {words(19)}."
    run = lint(tree.config("procedural"), outer, ext)
    assert_alerts(run, [hit(outer), hit(inner, 7)])


@pytest.mark.parametrize("bad", ["(open", "(a (b))", '"open', "“open", "“a “b” c”"])
def test_ambiguous_groups_skip_only_their_block(tree: StyleTree, bad: str) -> None:
    long = words(21)
    run = lint(tree.config("procedural"), f"{bad} {long}\n\n{long}", ".txt")
    assert_alerts(run, [hit(long, line=3)])


@pytest.mark.parametrize("ext", FORMATS)
def test_vertical_list_lead_and_items_are_separate(tree: StyleTree, ext: str) -> None:
    long = words(21)
    source = f"{words(20)}:\n\n1. {words(20)}\n2. {long}\n"
    assert_alerts(lint(tree.config("procedural"), source, ext), [hit(long, 4, 4)])


@pytest.mark.parametrize("ext", FORMATS)
def test_seven_bullets_are_not_a_paragraph(tree: StyleTree, ext: str) -> None:
    source = "Results:\n\n" + "- All passed.\n" * 7
    assert_alerts(lint(tree.config("descriptive"), source, ext), [])


SIX: Final = 'Écho? Ready! Read "one. two". Ask J. West. Wait (now! yes). End.'
SEVEN: Final = SIX + " Done."


@pytest.mark.parametrize("ext", FORMATS)
def test_only_descriptive_paragraphs_over_six(tree: StyleTree, ext: str) -> None:
    source = f"{SIX}\n\n{SEVEN}\n"
    assert_alerts(lint(tree.config("procedural"), source, ext), [])
    run = lint(tree.config("descriptive"), source, ext, via="file")
    assert_alerts(run, [(PARAGRAPH, 3, 1, len(SEVEN), "suggestion")])
    estimate(run, 7, 6)


def test_custom_limits_change_decisions(tree: StyleTree) -> None:
    base = tree.config("descriptive").read_text(encoding="utf-8")
    config = tree.write_config(
        "custom.ini",
        f"{base}{SENTENCE}[max] = 22\n{SENTENCE}[note_max] = 23\n{PARAGRAPH}[max] = 2\n",
    )
    for prefix, limit in [("", 22), ("NOTE: ", 23)]:
        long = words(limit + 1)
        run = lint(config, f"{prefix}{words(limit)}.\n\n{prefix}{long}", ".txt")
        assert_alerts(run, [hit(long, len(prefix) + 1, 3)])
        estimate(run, limit + 1, limit)
    run = lint(config, "Go. Run.\n\nGo. Run. Stop.", ".md")
    assert_alerts(run, [(PARAGRAPH, 3, 1, 14, "suggestion")])
    estimate(run, 3, 2)


def test_markdown_heading_fence_and_inline_code(tree: StyleTree) -> None:
    source = f"# {words(26)}\n\n```\n{SEVEN} {words(26)}\n```\n\nUse `{words(26)}`."
    assert_alerts(lint(tree.config("descriptive"), source, ".md"), [])


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize("mode", LIMITS)
@pytest.mark.parametrize("placement", ["plain", "before", "middle", "end", "end-dotted"])
@pytest.mark.parametrize("extra", [0, 1])
def test_inline_code_preserves_prose_limit_and_span(
    tree: StyleTree, mode: str, placement: str, via: Via, extra: int
) -> None:
    limit = LIMITS[mode]
    count = limit + extra
    tokens = words(count).split()
    code = "`status`" if placement == "end" else "`settings.ini`"
    if placement != "plain":
        tokens.insert({"before": 0, "middle": 10}.get(placement, count), code)
    sentence = " ".join(tokens) + "."
    run = lint(tree.config(mode), sentence, ".md", via=via)
    # Vale 3.30 maps the stop after a trailing mask to the first dot in the source.
    span = sentence.removesuffix("ini`.") if placement == "end-dotted" else sentence
    assert_alerts(run, [] if count == limit else [hit(span)])
    if count > limit:
        estimate(run, count, limit)
        assert run.alerts[0].match == sentence.replace(code, "*" * (len(code) - 2))


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize("mode", LIMITS)
def test_code_only_is_quiet_and_following_prose_keeps_columns(
    tree: StyleTree, mode: str, via: Via
) -> None:
    count = LIMITS[mode] + 1
    code = " ".join(f"`{word}`" for word in words(count).split())
    prefix = "Été? `cfg.load()`. "
    long = words(count) + "."
    source = f"{code}.\n\n{prefix}{long}"
    run = lint(tree.config(mode), source, ".md", via=via)
    assert_alerts(run, [hit(long, len(prefix) + 1, 3)])
    assert run.alerts[0].match == long
    estimate(run, count, LIMITS[mode])


@pytest.mark.property
@settings(max_examples=50, derandomize=True, deadline=None)
@given(
    tokens=st.lists(st.sampled_from(VOCAB), min_size=19, max_size=27),
    mode=st.sampled_from(tuple(LIMITS)),
    ext=st.sampled_from(FORMATS),
)
def test_single_unit_substitutions_preserve_limit(tokens: list[str], mode: str, ext: str) -> None:
    with TemporaryDirectory() as root:
        config = make_tree(Path(root), rules=RULES).config(mode)
        for unit in (tokens[0], '"two local files"', "read-only", "12 ms"):
            source = " ".join([unit, *tokens[1:]]) + "."
            run = lint(config, source, ext)
            assert_alerts(run, [hit(source)] if len(tokens) > LIMITS[mode] else [])
            if run.alerts:
                estimate(run, len(tokens), LIMITS[mode])
