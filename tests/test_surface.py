"""Behavior of the STE surface checks: semicolons and contractions.

Every test runs the installed Vale against a temporary style tree that holds only the two
rule files this module owns, so unfinished sibling styles cannot change the results.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from tests.support import (
    FORMATS,
    MODE_CONFIGS,
    REPO_ROOT,
    VALE_VERSION,
    VIAS,
    Expected,
    StyleTree,
    ValeRun,
    ValeToolError,
    Via,
    assert_alerts,
    make_tree,
    run_vale,
    vale_executable,
    vale_version,
)

SEMICOLON = "STE.Semicolon"
CONTRACTIONS = "STE.Contractions"
OWNED_RULES = ("STE/Semicolon.yml", "STE/Contractions.yml")
APOSTROPHES = ("'", "’")
Finding = tuple[str, str, int]
"""A required alert: ``(check, matched text, zero-based occurrence of that text)``."""


@pytest.fixture(scope="session")
def vale() -> str:
    executable = vale_executable()
    assert vale_version(executable) == VALE_VERSION
    return executable


@pytest.fixture
def tree(tmp_path: Path) -> StyleTree:
    return make_tree(tmp_path / "project", rules=OWNED_RULES)


def lint(vale: str, tree: StyleTree, mode: str, text: str, ext: str, via: Via) -> ValeRun:
    return run_vale(tree.config(mode), text, ext, via=via, cwd=tree.root, executable=vale)


def expected_alert(text: str, finding: Finding) -> Expected:
    """The warning for ``finding``: one-based line, one-based inclusive character columns."""
    check, needle, occurrence = finding
    index = -1
    for _ in range(occurrence + 1):
        index = text.index(needle, index + 1)
    line_start = text.rfind("\n", 0, index) + 1
    start = index - line_start + 1
    return (check, text.count("\n", 0, index) + 1, start, start + len(needle) - 1, "warning")


def assert_findings(run: ValeRun, text: str, findings: list[Finding]) -> None:
    assert_alerts(run, [expected_alert(text, finding) for finding in findings])
    assert run.exit_code == 0


def contractions(apostrophe: str) -> list[str]:
    negatives = [
        f"{word}n{apostrophe}t"
        for word in (
            "are could did does do had has have is must need should was were would".split()
        )
    ]
    negatives += [f"can{apostrophe}t", f"won{apostrophe}t"]
    pronouns = {
        "I": "m ve ll d",
        "you": "re ve ll d",
        "we": "re ve ll d",
        "they": "re ve ll d",
        "he": "s ll d",
        "she": "s ll d",
        "it": "s ll d",
        "that": "s",
        "there": "s",
        "what": "s",
    }
    positives = [
        f"{pronoun}{apostrophe}{ending}"
        for pronoun, endings in pronouns.items()
        for ending in endings.split()
    ]
    return negatives + positives


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize("ext", FORMATS)
@pytest.mark.parametrize("mode", list(MODE_CONFIGS))
def test_semicolon_and_contraction_are_flagged_once_each(
    vale: str, tree: StyleTree, mode: str, ext: str, via: Via
) -> None:
    text = "Don’t restart; wait.\n"
    run = lint(vale, tree, mode, text, ext, via)
    assert_findings(run, text, [(CONTRACTIONS, "Don’t", 0), (SEMICOLON, ";", 0)])
    assert [alert.match for alert in run.alerts if alert.check == CONTRACTIONS] == ["Don’t"]


VARIANTS: dict[str, tuple[str, list[Finding]]] = {
    "straight apostrophe": (
        "Don't restart; wait.\n",
        [(CONTRACTIONS, "Don't", 0), (SEMICOLON, ";", 0)],
    ),
    "uppercase": (
        "DON'T restart. I'M here; WE’LL wait.\n",
        [
            (CONTRACTIONS, "DON'T", 0),
            (CONTRACTIONS, "I'M", 0),
            (SEMICOLON, ";", 0),
            (CONTRACTIONS, "WE’LL", 0),
        ],
    ),
    "repeated targets": (
        "It’s odd; we can't wait; they’ll leave; they’ll stay.\n",
        [
            (CONTRACTIONS, "It’s", 0),
            (SEMICOLON, ";", 0),
            (CONTRACTIONS, "can't", 0),
            (SEMICOLON, ";", 1),
            (CONTRACTIONS, "they’ll", 0),
            (SEMICOLON, ";", 2),
            (CONTRACTIONS, "they’ll", 1),
        ],
    ),
    "unicode prefix": (
        "Élan; wait. Don’t go.\n",
        [(SEMICOLON, ";", 0), (CONTRACTIONS, "Don’t", 0)],
    ),
    "second line": (
        "First; line\nWon’t stop; ok\n",
        [
            (SEMICOLON, ";", 0),
            (CONTRACTIONS, "Won’t", 0),
            (SEMICOLON, ";", 1),
        ],
    ),
    "semicolon without spaces": ("a;b\n", [(SEMICOLON, ";", 0)]),
    "wrapped paragraph": (
        "A wrapped line with don’t\nand a second line; here\n",
        [(CONTRACTIONS, "don’t", 0), (SEMICOLON, ";", 0)],
    ),
}


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize("ext", FORMATS)
@pytest.mark.parametrize("name", list(VARIANTS))
def test_spans_cover_each_target_in_both_formats(
    vale: str, tree: StyleTree, name: str, ext: str, via: Via
) -> None:
    text, findings = VARIANTS[name]
    assert_findings(lint(vale, tree, "descriptive", text, ext, via), text, findings)


@pytest.mark.parametrize("ext", FORMATS)
@pytest.mark.parametrize("apostrophe", APOSTROPHES)
def test_every_listed_contraction_is_flagged_whole(
    vale: str, tree: StyleTree, apostrophe: str, ext: str
) -> None:
    forms = contractions(apostrophe)
    assert len(forms) == len(set(forms)) == 17 + 28
    lines = [f"Then {form} now." for form in forms]
    lines += [f"{form.capitalize()} now." for form in forms]
    text = "\n".join(lines) + "\n"
    run = lint(vale, tree, "descriptive", text, ext, "stdin")
    expected: list[Expected] = []
    for number, line in enumerate(lines, start=1):
        first = line.removeprefix("Then ").removesuffix(" now.")
        start = line.index(first) + 1
        expected.append((CONTRACTIONS, number, start, start + len(first) - 1, "warning"))
    assert_alerts(run, expected)


QUIET: dict[str, str] = {
    "singular possessive": "The agent’s log is intact.\n",
    "straight possessive": "The agent's log is intact.\n",
    "plural possessive": "The agents’ logs are intact.\n",
    "full forms": "Do not restart. We will wait. It is late. They cannot stop. I am here.\n",
    "missing apostrophe": "Dont restart and cant wait.\n",
    "not a listed form": "The rock’n’roll sign says o’clock at the ma’am desk.\n",
    "unlisted contraction": "Let’s go and y’all stay.\n",
    "inline code": "Run `don't; stop` now.\n",
    "double backtick code": "Run ``can’t; stop`` now.\n",
    "fenced code": "Text.\n\n```\ndon't; stop\n```\n\nMore text.\n",
    "tilde fence": "Text.\n\n~~~\ndon’t; stop\n~~~\n",
    "indented code": "Text.\n\n    don't; stop\n",
    "link destination": "[the page](https://example.com/don't;stop) is here.\n",
    "image destination": "![alt text](https://example.com/won't;stop.png) is here.\n",
    "autolink": "<https://example.com/it's;x> is here.\n",
    "named entities": "Use a &amp; b, &lt;tag&gt; and &copy; marks.\n",
    "html comment": "Text <!-- don't; stop --> here.\n",
}


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize("mode", list(MODE_CONFIGS))
@pytest.mark.parametrize("name", list(QUIET))
def test_protected_and_unrelated_text_stays_quiet(
    vale: str, tree: StyleTree, name: str, mode: str, via: Via
) -> None:
    run = lint(vale, tree, mode, QUIET[name], ".md", via)
    assert_alerts(run, [])
    assert run.exit_code == 0 and run.stdout.strip() == "{}"


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize("name", ["inline code", "fenced code", "tilde fence", "indented code"])
def test_text_format_has_no_implied_syntax_protection(
    vale: str, tree: StyleTree, name: str, via: Via
) -> None:
    text = QUIET[name]
    findings: list[Finding] = [(SEMICOLON, ";", 0)]
    findings.append((CONTRACTIONS, "don't" if "don't" in text else "don’t", 0))
    markdown = lint(vale, tree, "descriptive", text, ".md", via)
    assert_alerts(markdown, [])
    assert_findings(lint(vale, tree, "descriptive", text, ".txt", via), text, findings)


def test_plural_possessive_and_full_forms_stay_quiet_in_text(vale: str, tree: StyleTree) -> None:
    for name in ("singular possessive", "plural possessive", "full forms", "missing apostrophe"):
        assert_alerts(lint(vale, tree, "descriptive", QUIET[name], ".txt", "stdin"), [])


MARKDOWN_PROSE: dict[str, tuple[str, list[Finding]]] = {
    "list item": (
        "- can’t stop; wait\n- Do not stop\n",
        [(CONTRACTIONS, "can’t", 0), (SEMICOLON, ";", 0)],
    ),
    "ordered list": ("1. Don't wait; go\n", [(CONTRACTIONS, "Don't", 0), (SEMICOLON, ";", 0)]),
    "heading": ("# Don’t panic; read\n", [(CONTRACTIONS, "Don’t", 0), (SEMICOLON, ";", 0)]),
    "block quote": ("> quote; can’t\n", [(SEMICOLON, ";", 0), (CONTRACTIONS, "can’t", 0)]),
    "table cell": (
        "| a | b; c |\n|---|---|\n| don’t | x |\n",
        [(SEMICOLON, ";", 0), (CONTRACTIONS, "don’t", 0)],
    ),
    "emphasis": (
        "Do *not*, it’s **bad; really**.\n",
        [(CONTRACTIONS, "it’s", 0), (SEMICOLON, ";", 0)],
    ),
    "link text": (
        "[don’t; wait](https://example.com) here\n",
        [
            (CONTRACTIONS, "don’t", 0),
            (SEMICOLON, ";", 0),
        ],
    ),
    "prose after fence": (
        "```\ndon't; x\n```\n\nThen don't; stop\n",
        [(CONTRACTIONS, "don't", 1), (SEMICOLON, ";", 1)],
    ),
}


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize("name", list(MARKDOWN_PROSE))
def test_markdown_prose_blocks_are_checked_at_source_columns(
    vale: str, tree: StyleTree, name: str, via: Via
) -> None:
    text, findings = MARKDOWN_PROSE[name]
    assert_findings(lint(vale, tree, "procedural", text, ".md", via), text, findings)


APOSTROPHE_ENTITIES = ("&rsquo;", "&apos;", "&#39;", "&#x27;", "&#8217;", "&#x2019;")


@pytest.mark.parametrize("mode", list(MODE_CONFIGS))
@pytest.mark.parametrize("entity", APOSTROPHE_ENTITIES)
def test_vale_limitation_apostrophe_entities_are_rewritten_before_any_rule_runs(
    vale: str, tree: StyleTree, entity: str, mode: str
) -> None:
    """Limitation probe, not desired behavior: Vale 3.30.0 rewrites these entities to a plain
    apostrophe before parsing, so no rule or config can tell them from a literal contraction.
    Remove or invert this test when a Vale release stops doing that."""
    word = f"Don{entity}t"
    run = lint(vale, tree, mode, f"{word} restart.\n", ".md", "stdin")
    assert_alerts(run, [(CONTRACTIONS, 1, 1, len(word), "warning")])
    assert [alert.match for alert in run.alerts] == ["Don't"]


@pytest.mark.parametrize("mode", list(MODE_CONFIGS))
def test_vale_limitation_numeric_semicolon_entity_is_reported_at_its_terminator(
    vale: str, tree: StyleTree, mode: str
) -> None:
    """Limitation probe, not desired behavior: Markdown decodes the entity, so the rule sees a
    literal semicolon and Vale places it on the entity's closing character."""
    run = lint(vale, tree, mode, "Wait&#59; go.\n", ".md", "stdin")
    assert_alerts(run, [(SEMICOLON, 1, 9, 9, "warning")])


def test_shipped_rules_are_warnings_without_replacements() -> None:
    for relative in OWNED_RULES:
        rule = (REPO_ROOT / "styles" / relative).read_text(encoding="utf-8")
        assert "\nlevel: warning\n" in rule
        assert "\nswap:" not in rule and "\naction:" not in rule


def test_tree_holds_only_owned_rules_and_fresh_copies(tree: StyleTree) -> None:
    found = sorted(
        path.relative_to(tree.styles).as_posix()
        for path in tree.styles.rglob("*")
        if path.is_file()
    )
    assert found == sorted(OWNED_RULES)
    for relative in OWNED_RULES:
        shipped = (REPO_ROOT / "styles" / relative).read_bytes()
        assert (tree.styles / relative).read_bytes() == shipped


def test_modes_do_not_change_rule_results(vale: str, tree: StyleTree) -> None:
    text = "Don’t restart; wait. It's late; we can’t stay.\n"
    runs = [lint(vale, tree, mode, text, ".md", "stdin") for mode in MODE_CONFIGS]
    assert [run.alerts for run in runs][0] == [run.alerts for run in runs][1]
    assert len(runs[0].alerts) == 5


def test_malformed_rule_is_rejected_not_ignored(vale: str, tree: StyleTree) -> None:
    broken = tree.root / "broken"
    _ = shutil.copytree(tree.root, broken)
    rule = broken / "styles" / "STE" / "Contractions.yml"
    _ = rule.write_text("extends: existence\nmessage: x\nlevel: warning\nraw:\n  - '('\n")
    with pytest.raises(ValeToolError):
        _ = run_vale(
            broken / MODE_CONFIGS["descriptive"],
            "Don’t stop.\n",
            ".md",
            via="stdin",
            cwd=broken,
            executable=vale,
        )


def test_wrong_expectation_is_rejected(vale: str, tree: StyleTree) -> None:
    text = "Don’t stop; go.\n"
    run = lint(vale, tree, "descriptive", text, ".md", "stdin")
    with pytest.raises(AssertionError):
        assert_findings(run, text, [(CONTRACTIONS, "Don’t", 0)])
    with pytest.raises(AssertionError):
        assert_alerts(run, [(CONTRACTIONS, 1, 1, 4, "warning"), (SEMICOLON, 1, 11, 11, "warning")])
    with pytest.raises(AssertionError):
        assert_alerts(
            run, [(CONTRACTIONS, 1, 1, 5, "suggestion"), (SEMICOLON, 1, 11, 11, "warning")]
        )
