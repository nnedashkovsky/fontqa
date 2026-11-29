---
id: charset.required
title: The project's own character sets are complete
summary: Every character of each character set the project requires is in the font.
category: C
level: designer
severity: medium
action: fix
applies: All fonts, when the project gives a character set.
related: charset.store_minimum, charset.family_same
sources:
  - Font QA, own character sets (docs in README) | https://github.com/nnedashkovsky/fontqa
---

## What it checks

A studio or a client can specify the characters a font must have: a house Latin, a market's list, the characters of a brand. The set is given to Font QA as a file or as text; the check reports every character of it that a style lacks.

## Why it matters

A set that was asked for is part of the specification. A font without one of its characters shows a fallback glyph in that place, in a different design, in the client's text. The standard sets (Adobe Latin, Windows code pages, Google Fonts) cannot describe a house's own list, which is why it is given separately.

## How it is checked

The set is read from text, from `U+0041`, `U+0410-044F` or `0x20AC` codes and ranges, from glyph names (`uni20AC`, `u1F600`, Adobe Glyph List names such as `Euro`), or from a FontLab `.nam` file; every form that describes the same characters gives the same set. A mistake in the file (an unknown name, a reversed range) stops the run with its place, never a silent gap.

For every style the characters missing from its cmap are listed. Styles with the same gaps share one finding per set, with the number of missing characters and the Unicode blocks they belong to. The set is also listed first in the Coverage section, under "Yours".

## When it does not apply

Without a set the check is **not performed** and is listed as such; it never passes by default.

Glyphs without a code point (alternates, small caps) cannot be described by a character set.

## How to fix

Draw the missing characters. The Coverage section copies their glyph names for Glyphs' Add Glyphs. If a character is not wanted any more, take it out of the set.

## Example

| Set | Style | |
|---|---|---|
| House Latin: A–Z, Ā, € | has all but Ā (U+0100) | 1 character of "House Latin" missing (Latin Extended-A 1) |
