---
id: outline.zones
title: Letters of one kind end on one line
summary: Round letters go past the baseline and the x-height by one amount, flat ones end on the line.
category: C
level: designer
severity: low
action: fix
applies: Fonts and sources with Latin or Cyrillic letters or figures.
related: outline.near_straight, metrics.x_cap_height, glyphs.brackets
sources:
  - Adobe Type 1 Font Format, chapter 5: alignment zones and overshoot | https://adobe-type-tools.github.io/font-tech-notes/pdfs/T1_SPEC.pdf
  - Glyphs, Manual PostScript hinting | https://glyphsapp.com/learn/hinting-manual-postscript-hinting
---

## What it checks

Where letters end, group by group: round small letters (`a b c d e o s u`), flat ones (`h i k m n r x z`), round and flat capitals, ascenders, descenders, round and flat figures, and the Cyrillic letters of the same kinds.

## Why it matters

Round letters reach a little past the line, all by the same amount. One that stops short looks smaller than its neighbours. Hinting makes it worse: only what lies in the alignment zone snaps to the pixel line, so at small sizes the letter is a whole pixel lower or higher.

## How it is checked

1. A group has a line when at least four letters are there and 70 % of them end within 1.5 thousandths of the em of each other. Cyrillic `е` with the drawing of `e` does not count twice.
2. In a family of three styles or more, a letter is reported when it leaves the line by more than 2.5 in this style and at least two thirds of the styles agree on another place for it. From 5 on it is a Fix, below that a question.
3. One font alone: more than 4.5 off, and no more than two letters of the group. It is always a question.
4. More than 40 off is another form (figures of old style, a letter with a tail) and is left alone.

Edges that a design may move are not looked at: the tails of `t` and `л`, the points of `M N W`, the arm of `К`, the head of `ß`, the ends of `6` and `9`, the flat `3`.

## When it does not apply

Groups without a common line: handwriting, letters that jump on purpose.

## How to fix

Move the extreme points of the letter to the line of the others. In the source, check the alignment zones of the master and look at the letters outside them.

## Example

| Letters | Foot | |
|---|---|---|
| `c d e o s` | −12 | good |
| `b` | −21 | bad: outside the zone, one pixel lower at small sizes |
