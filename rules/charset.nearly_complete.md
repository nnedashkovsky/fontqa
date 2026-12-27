---
id: charset.nearly_complete
title: Character sets are complete or clearly not meant
summary: No named character set lacks only a few of its characters.
category: C
level: designer
severity: low
action: confirm
applies: All fonts.
related: charset.store_minimum, charset.required, charset.languages_almost
sources:
  - Unicode, mapping tables of legacy code pages | https://www.unicode.org/Public/MAPPINGS/
  - WHATWG Encoding Standard, how browsers read legacy encodings | https://encoding.spec.whatwg.org/
---

## What it checks

The font is compared with the named character sets of the Coverage section: Windows code pages, Latin 1, Big5, HKSCS, GBK, Shift JIS, the Adobe and Google Fonts sets. A set that is **almost** there, with 1 % or less of it missing, is reported with the characters it lacks.

## Why it matters

A font with 13 728 of the 13 742 characters of Big5 was clearly drawn for Big5. The missing 14 are usually forgotten, not left out: a bullet, a full-width currency sign, a character added to the standard last year. A text in that encoding shows exactly those characters in another font.

## How it is checked

1. For every named set the missing characters are counted. A set lacking more than 1 % is not reported: the font does not claim it.
2. All nearly complete sets go into one finding, with every missing character and the sets that want it.
3. Encodings that texts are written in (Windows, ISO, East Asian) give **Confirm**, East Asian ones with medium severity. If only Adobe or Google Fonts sets are short, it is a hint: **Harmless**.
4. Windows-1252 in a Latin font is left to *Western European minimum for stores*.

## When it does not apply

Fonts far from every set pass silently.

## How to fix

Add the characters; the Coverage section copies their names for Add Glyphs. Or stop promising the set.

## Example

| Set | Has | |
|---|---|---|
| Big5 (cp950) | 13 728 of 13 742 | confirm: ¯ ‧ ▓ ￥ and ten more |
| HKSCS | 5 032 of 5 033 | confirm: 㗩 U+35E9 |
| GBK | 16 096 of 21 791 | not reported: another character set |
