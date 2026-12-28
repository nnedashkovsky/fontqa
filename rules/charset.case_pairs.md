---
id: charset.case_pairs
title: Every letter has both cases
summary: No capital is without its small letter, no small letter without its capital.
category: C
level: designer
severity: low
action: confirm
applies: Fonts with Latin, Cyrillic or Greek letters in both cases.
related: charset.nearly_complete, charset.languages_almost
sources:
  - Unicode Character Database, case mapping | https://www.unicode.org/reports/tr44/#Casemapping.txt
---

## What it checks

Letters of Latin, Cyrillic and Greek whose other case is not in the font.

## Why it matters

`Ё` is there, `ё` is not: a word looks right in a heading and falls apart in the text, where the missing letter comes from another font. In a drawn alphabet a single gap is a slip, and it is a letter's work to close it.

## How it is checked

1. In every script, letters are paired by the case mapping of Unicode.
2. A script with fewer than ten complete pairs is left alone: signs of formulas (`Δ Ω μ π`), or an alphabet of one case.
3. So is one where more letters are single than paired.
4. Letters with one case in practice are left out: `ƒ µ ª º ß ı ſ ŉ ĸ`. Rare letters of phonetic and historic alphabets are not looked at.

## When it does not apply

Fonts with capitals only, small capitals only, or one case by design.

## How to fix

Draw the other case, or take the lone letter out: half a pair helps nobody.

## Example

| Font | |
|---|---|
| `Ё ё`, `І і` | good |
| `Ё` without `ё` | worth a look |
