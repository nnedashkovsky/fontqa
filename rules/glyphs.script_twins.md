---
id: glyphs.script_twins
title: Letters two scripts share are the same
summary: Cyrillic А and Latin A, о and o, і and i have one drawing, one width and the same side bearings.
category: C
level: designer
severity: medium
action: fix
applies: Fonts and sources with eight or more letters that Latin shares with Cyrillic or Greek.
related: glyphs.canonical_twins, glyphs.mixed_up, widths.near_equal
sources:
  - Unicode Technical Standard 39, confusable letters | https://www.unicode.org/reports/tr39/
---

## What it checks

`А В Е К М Н О Р С Т Х а е о р с у х і ј ѕ` and their Greek counterparts against the Latin letters they look like: the outline, the side bearings, the advance width.

## Why it matters

The shape is drawn once. When the Latin letter is edited later and its twin is a copy, not a component, the twin is left behind. In a Russian text the letter then differs from the same letter in an English name beside it.

## How it is checked

1. The check speaks up only when at least eight pairs are there and 70 % of them agree to the point.
2. **The same outline, other spacing**: always reported. From 10 thousandths of the em on it is a Fix, below that a question.
3. **Drawn a little differently**: the edges are up to 25 apart, the widths up to 40. Reported unless several styles of the family have it so. `К к` are left out: their arms are often drawn apart from `K k`.

A twin that differs more is another letterform and is left alone, like the narrow Greek `ο` of some text faces.

## When it does not apply

Fonts of one script, and families whose scripts are drawn apart from each other.

## How to fix

Make the letter a component of its twin, or copy the outline with both side bearings. If the spacing is different on purpose, accept the finding with a word on why.

## Example

| Pair | Width | |
|---|---|---|
| `о` and `o` | 560, 560 | good |
| `і` and `i` | 217, 250 | bad: the width was changed in one of them |
