---
id: layout.marks
title: Combining marks are positioned
summary: A font that has combining accents has a mark feature that places them, and no vowel or common accent is left without anchors.
category: D
level: designer
severity: low
action: confirm
applies: Fonts that encode combining marks (U+0300–U+036F).
related: glyphs.mark_widths
sources:
  - OpenType feature registry, mark | https://learn.microsoft.com/en-us/typography/opentype/spec/features_ko#tag-mark
---

## What it checks

If the font has combining accents (the characters U+0300–U+036F: combining acute, grave, dieresis…), it must also have the OpenType `mark` feature, which attaches each accent to the right place on its letter.

In a font that has the feature, two gaps are looked for: a **vowel without anchors** while the other vowels have them, and a **common accent without an anchor** while the others have one.

## Why it matters

Many texts write accented letters as two characters: a base letter followed by a combining accent. Vietnamese is typed this way; text from databases, macOS file names and some web content is stored this way (Unicode decomposed form). When the font has the finished letter (é), the program puts it in place of the pair, so most European text looks right anyway. For the rest, without `mark` the accent sits wherever its own outline puts it — usually floating at a fixed height, off-centre on narrow letters, colliding with capitals.

## How it is checked

The font's characters are searched for combining marks in the range U+0300–U+036F. If there is at least one and GPOS has no `mark` feature, the font is reported: **Confirm** with five marks or more (medium), **Harmless** with fewer, since one or two marks are usually there for a component, not for typing.

When the feature exists, the letters and marks it knows are read from GPOS:

1. Vowels go in groups: `AEIOU`, `aeou`, and their Cyrillic and Greek counterparts. One or two of a group without anchors, while three or more have them, are a question.
2. Of the common marks (grave, acute, circumflex, tilde, macron, breve, dot, dieresis, ring, double acute, caron, dot and comma below, cedilla, ogonek), fewer than half without an anchor are a question.

## When it does not apply

Fonts without combining marks in that range. Letters other than vowels are not looked at: which consonants take marks is a choice.

## How to fix

Add anchors to the base letters and the marks (`top`, `bottom`, and `_top`, `_bottom` on the marks) so that the export builds `mark` (and `mkmk` for stacked accents). In Glyphs, anchors can be added automatically with Glyph → Set Anchors; check them in every master.

## Example

| Text | With mark | Without mark |
|---|---|---|
| e + ◌́ | é, accent centred over e | accent at its own position, often off-centre |
| A + ◌̈ | Ä, dieresis above the capital | dieresis collides with the A |
| `a e o` have a top anchor, `u` has none | | worth a look: `u` + ◌́ falls apart |
