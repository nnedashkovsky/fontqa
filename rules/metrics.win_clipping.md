---
id: metrics.win_clipping
title: Nothing is clipped on Windows
summary: The Windows ascent and descent (usWinAscent, usWinDescent) cover every letter of the font.
category: F
level: designer
severity: medium
action: fix
applies: All fonts with an OS/2 table.
related: metrics.family_vertical, metrics.x_cap_height
sources:
  - OpenType spec, OS/2 usWinAscent and usWinDescent | https://learn.microsoft.com/en-us/typography/opentype/spec/os2#uswinascent
---

## What it checks

Programs that draw text with the classic Windows engine (GDI) show only what lies between `usWinAscent` above the baseline and `usWinDescent` below it. The check looks for letters that reach past that box: a capital with an accent, a stacked Vietnamese accent, a letter with a comma below.

## Why it matters

Anything outside the box is **cut off** there: the rings of Å and Ů, the comma of Ț. The same text looks fine on a Mac and in modern Windows programs, so it is often found only by a customer.

A cut Ö is seen by everyone who reads German; a cut Ǻ by almost nobody. The finding tells the two apart.

## How it is checked

1. If the font's bounding box fits the win metrics, the check passes.
2. Otherwise every encoded letter is measured. Letters of the European Windows code pages (Latin, Cyrillic, Greek, Turkish, Baltic) count as **common**.
3. A common letter that sticks out by more than 2 % of the em → **Fix**, medium.
4. Only rare letters, or common ones by less than that → **Confirm**, low.
5. Only symbols, brackets or glyphs without a character → **Harmless**.

The letters are listed with the number of units they stick out, the largest first.

## When it does not apply

Fonts without an OS/2 table.

## How to fix

Raise `usWinAscent` / `usWinDescent` to the font's extremes. In Glyphs, set the custom parameters winAscent and winDescent with the same values in every master, or leave them unset so that Glyphs calculates them from the bounding box at export. Raising them does not change line spacing on macOS or in apps that use the typo metrics.

## Example

| | Win metric | Glyph extreme | |
|---|---|---|---|
| Ascent | 1000 | Ǻ at 980 | good |
| Ascent | 900 | Ǻ at 980 | bad: the ring is cut off |
| Descent | 300 | ţ at −260 | good |
