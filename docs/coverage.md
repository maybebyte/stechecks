# Coverage

This page describes what each STEChecks check does, how to read its findings
and where it falls short. Every check is advisory. A finding asks for review,
and the absence of findings proves nothing about the text.

All examples are Markdown. Columns in the expected output count from 1.

## STE.SentenceLength

- Level: suggestion
- Modes: both. The limit is 25 words in descriptive mode and 20 in procedural
  mode. A paragraph that opens with `NOTE:` keeps a limit of 25 in both modes.

Flags any sentence whose estimated word count is over the limit and reports the
count. Headings are ignored. Text inside parentheses is counted as its own
sentence, apart from the sentence around it. Common abbreviations such as
`e.g.`, `i.e.` and `a.m.`, initials, `No. 5` and a number with a unit such as
`10 mm` each count as one word.

Example (procedural mode):

```text
Open the panel and then check that each of the cables in the left bay is fully seated before you close the panel again.
```

```text
1:1 STE.SentenceLength  Sentence length estimate: 24 words, limit 20. Split this sentence.
```

Descriptive mode passes the same sentence, because 24 is under its limit of 25.

Limits:

- Counts are estimates. Titles, formulas, multiword names, unusual units and
  rich formatting aren't recognized, so they can make a sentence look longer or
  shorter than it is.
- A quotation counts as a single word. A block with an unpaired quotation mark
  or unpaired parentheses is skipped completely.
- In plain text, only simple list markers at the start of a line (`-`, `+`,
  `*`, `•`, `1.` or `1)`) split items. Other list layouts can merge into one
  long sentence.

## STEDescription.ParagraphLength

- Level: suggestion
- Modes: descriptive only. The limit is six sentences.

Flags a paragraph with more than six sentences and reports the count. The
whole paragraph is highlighted.

Example (descriptive mode):

```text
The pump starts. The valve opens. Oil flows. The gauge rises. The light turns green. The alarm stops. The cycle ends.
```

```text
1:1 STEDescription.ParagraphLength  Paragraph length estimate: 7 sentences, limit 6. Split this paragraph.
```

Limits:

- Sentence counts are estimates and share the abbreviation handling of
  `STE.SentenceLength`.
- A paragraph with an unpaired quotation mark or unpaired parentheses is
  skipped.
- A plain text paragraph that contains list markers is skipped, so its bullets
  aren't counted as sentences. Markdown list items aren't part of a paragraph
  and are never counted.

## STE.Semicolon

- Level: warning
- Modes: both

Flags every semicolon in body text.

Example:

```text
Do not retry; wait for the server.
```

```text
1:13 STE.Semicolon  Semicolon found. Write two separate sentences instead.
```

Rewritten as `Do not retry. Wait for the server.`, the text is quiet.

Limits:

- Semicolons inside quotations and parentheses are flagged too. Code spans and
  code blocks are ignored, as Vale ignores them by default.

## STE.Contractions

- Level: warning
- Modes: both

Flags common English contractions: negatives such as `don't`, `can't` and
`won't`, pronoun forms such as `I'm`, `you're`, `it's` and `they'll`, and
`that's`, `there's` and `what's`. Straight and curly apostrophes both match, in
any letter case.

Example:

```text
Don't restart the server.
```

```text
1:1 STE.Contractions  Contraction 'Don't' found. Write the full words.
```

Limits:

- The list is fixed. Other contractions and informal forms such as `y'all`
  aren't flagged.
- `it's` and `that's` are flagged even where they stand for "it has" or
  "that has".

## STE.ComplexVerb

- Level: suggestion
- Modes: both

Flags two pairings when the verb is one of eight action verbs: update, change,
restart, install, run, expire, copy and cause.

- A form of "have" followed by a past participle, such as `has updated`
- A form of "be" followed by an `-ing` form, such as `is running`

Example:

```text
The script has updated the file.
```

```text
1:12 STE.ComplexVerb  STE.ComplexVerb: An auxiliary precedes a participle. Review whether a simpler tense preserves the meaning.
```

Limits:

- No other verbs are checked.
- Passive forms (`is installed`) and modal forms (`will run`) aren't
  flagged.
- A compound tense can be the right choice. Keep it when a simpler tense would
  change the meaning.

## STE.ListItems

- Level: suggestion
- Modes: both, Markdown only

Looks at each Markdown list item of two or more words. It flags an item that
starts with a lowercase word and an item that ends with a comma.

Example:

```text
- check the cable,
- Close the cover.
```

```text
1:3  STE.ListItems  STE.ListItems: This item starts with a lowercase word. Review its capitalization.
1:18 STE.ListItems  STE.ListItems: This item ends with a comma. Review its punctuation.
```

Limits:

- Plain text lists aren't checked.
- Vale passes each item without its final period, so a missing or extra period
  can't be detected.
- Single-word items such as `close` or `cables,` aren't checked at all.
- Items that start with a digit, a symbol or a mixed case word such as `iOS`
  aren't checked.

## STE.NoteCommands

- Level: suggestion
- Modes: both

Flags a paragraph that starts with `NOTE:` (any letter case) followed directly
by a phrase that usually opens an instruction: `make sure that`, `do not`,
`you must`, or `restart the`, `check the`, `remove the`, `save the` or
`close the` followed by whitespace and then a letter or number. Whitespace
before the label is allowed.
The finding covers the label and the opening phrase, not the word after `the`.

`NOTE: Check the 2 cables.` is flagged. `NOTE: Check the "x".` and a note that
ends right after `the` aren't.

Example:

```text
NOTE: Do not remove the cover.
```

```text
1:1 STE.NoteCommands  STE.NoteCommands: This note opens with a possible instruction. Review whether it belongs in a step.
```

`NOTE: The cover is hot.` is quiet.

Limits:

- Only these openings are recognized. An instruction later in the note, or one
  that starts with another verb, isn't flagged.
- Labels other than `NOTE:`, such as `CAUTION:` or `Tip:`, aren't checked.

## Not covered

STEChecks doesn't check vocabulary, word meanings, grammar beyond the patterns
above, or document structure. It doesn't check whether text is accurate, safe
or complete.
