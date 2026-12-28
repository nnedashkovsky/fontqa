---
id: outline.near_straight
title: Straight lines are straight
summary: No long line misses the vertical or the horizontal by a hair.
category: C
level: designer
severity: low
action: confirm
applies: Fonts and sources, letters and signs of European text.
related: outline.zones, outline.extrema, outline.fractional
sources:
  - Glyphs, Drawing good paths | https://glyphsapp.com/learn/drawing-good-paths
---

## What it checks

Lines longer than 150 thousandths of the em that lean by 3 or less.

## Why it matters

A stem that is two units wider at the top than at the foot is no design, it is a point that slipped, often in interpolation or when a stem was moved by hand. In a headline on screen it makes a step in the edge. A hinter looks for vertical stems and does not take this one for a stem.

## How it is checked

1. Every line that a glyph draws itself is measured. What a component brings is reported once, for the letter it comes from.
2. In slanted fonts only the horizontal lines are looked at: a diagonal may come close to the vertical there.
3. When more than a tenth of the glyphs have such lines, they are drawn that way, and nothing is reported.

It is always a question: a slightly flared stem can be meant.

## When it does not apply

Glyphs outside Latin, Greek, Cyrillic and the signs that go with them. Curves.

## How to fix

Select the two end points of the line and give them one x (or y). In Glyphs, hold Shift while moving a point, or set the coordinate in the Info box for both.

## Example

| Left stem of `H` | |
|---|---|
| x = 80 at the foot, 80 at the top | good |
| x = 80 at the foot, 82 at the top | bad: off by 2 |
