# STEChecks for Vale

STEChecks is a small set of [Vale](https://vale.sh) checks for plain, controlled
technical prose. They flag long sentences, long paragraphs, semicolons,
contractions, some compound verb forms, untidy list items and notes that read like
instructions.

Every finding is a prompt for review. A reader still has to decide whether the
text needs to change, and a clean run doesn't mean a document meets any writing
standard. STEChecks doesn't certify text, and it never rewrites it.

## Requirements

- Vale 3.30.0
- Local Markdown (`.md`) or plain text (`.txt`) files

No build step, plugins or extra styles are needed. You need the two config files
and the `styles/` directory.

## Installation

From the root of a checkout of
[maybebyte/stechecks](https://github.com/maybebyte/stechecks), run the examples
directly or copy the checks into a new directory. Replace `/path/to/your/project`
with the path to an existing project. The first command stops the installation
if `stechecks` already exists there.

```sh
(
  dest=/path/to/your/project/stechecks
  mkdir "$dest" &&
    cp .vale.ini procedure.ini "$dest/" &&
    cp -R styles "$dest/"
)
```

After a successful copy, run the examples from the new `stechecks` directory.
Keep `.vale.ini`, `procedure.ini` and `styles/` together. If a copy fails,
inspect the partial directory before retrying.

## Modes

You pick the mode by choosing a config. STEChecks never guesses from the
document's structure.

| Mode | Config | Sentence limit | Paragraph check |
|---|---|---:|---|
| Descriptive | `.vale.ini` | 25 words | On, 6 sentences |
| Procedural | `procedure.ini` | 20 words | Off |

Paragraphs that open with `NOTE:` keep the 25-word limit in both modes.
Each config sets `StylesPath = styles`, and Vale resolves it relative to the
config file, so you can run from any directory if you pass the config's path.

## Usage

Check a file in descriptive mode. The subshell sets `set -C`, so the command
stops without touching anything if `example.md` already exists:

```sh
(set -C && printf '%s\n' 'Do not retry; wait for the server.' > example.md && vale --no-global --config=.vale.ini --output=JSON example.md)
```

Check text from stdin in procedural mode:

```sh
printf '%s\n' 'Do not retry; wait for the server.' | vale --no-global --config=procedure.ini --ext=.md --output=JSON
```

Both commands report one `STE.Semicolon` warning at line 1, column 13, and exit
with status 0. Rewrite the text as two sentences and the run is quiet:

```sh
printf '%s\n' 'Do not retry. Wait for the server.' | vale --no-global --config=.vale.ini --ext=.md --output=JSON
```

This prints `{}` and exits with status 0.

Some notes on these commands:

- `--no-global` keeps a personal Vale config from adding or changing checks.
- With stdin, `--ext` tells Vale how to parse the text. Use `.md` or `.txt`.
- Vale exits with status 0 when it finds only warnings and suggestions. Read
  the output, not just the exit status.

### Unsupported suffixes

The configs apply only to `*.md` and `*.txt`. Vale doesn't treat any other
suffix, such as `.rst` or `.adoc`, as an error. It prints `{}` and exits with
status 0, which looks exactly like a clean run:

```sh
printf '%s\n' 'Do not retry; wait for the server.' | vale --no-global --config=.vale.ini --ext=.rst --output=JSON
```

If a run is unexpectedly quiet, check the file suffix or the `--ext` value
first.

## Checks

| ID | Level | Modes | What it flags |
|---|---|---|---|
| `STE.SentenceLength` | suggestion | Both | Sentences over the word limit |
| `STEDescription.ParagraphLength` | suggestion | Descriptive | Paragraphs over six sentences |
| `STE.Semicolon` | warning | Both | Any semicolon in body text |
| `STE.Contractions` | warning | Both | Common English contractions |
| `STE.ComplexVerb` | suggestion | Both | Some auxiliary plus participle forms |
| `STE.ListItems` | suggestion | Both | Markdown list items with a lowercase start or a trailing comma |
| `STE.NoteCommands` | suggestion | Both | `NOTE:` paragraphs that open like an instruction |

[docs/coverage.md](docs/coverage.md) describes each check, with examples and
known limits.

## Review judgment

These checks work on surface patterns. They can't tell what a sentence means, so
expect both misses and false alarms. Treat suggestions as questions and warnings
as likely edits. A long sentence can still be the clearest option, and a
compound verb can carry a meaning that a simpler tense would lose. When a
finding is wrong for your text, keep the text.

## Known limitations

- Word and sentence counts are estimates. Abbreviations, numbers with units,
  quotations, parentheses, titles and formulas can throw them off. Blocks with
  unpaired quotation marks or parentheses are skipped rather than guessed at.
- `STE.ComplexVerb` knows only a short list of verbs.
- `STE.ListItems` works only on Markdown lists, skips single-word items and
  can't see an item's final period.
- Only English text is supported.
- Vocabulary isn't checked. STEChecks has no dictionary of approved or
  unapproved words.

## Tests

The test suite needs Python 3.11 or later, with `pytest` and `hypothesis`
installed, and Vale 3.30.0 on your `PATH`. From the repository root, run:

```sh
python -m pytest -q tests
```

## License

STEChecks is released under the MIT License. See [LICENSE](LICENSE).
