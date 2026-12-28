---
id: outline.stray
title: No contour is there for nothing
summary: No contour lies in one place twice, hides inside the letter or is a speck of a few units.
category: C
level: designer
severity: low
action: confirm
applies: All fonts and sources.
related: outline.filled, outline.overlap_leftovers, outline.zero_length
sources:
  - OpenType spec, glyf table | https://learn.microsoft.com/en-us/typography/opentype/spec/glyf
---

## What it checks

Contours that add nothing to the letter:

- one contour lying **twice** in the same place;
- a contour **hidden** in the black of the letter;
- a **speck** of a few units, usually left by a click in the edit view.

## Why it matters

The letter looks right, so nobody notices. But the edges get darker on screen where a contour is doubled, a plotter or an engraver cuts the line twice, text turned into outlines shows the extra shapes, and a speck far from the letter changes its bounds, by which programs place and clip it.

## How it is checked

1. **Twice**: two contours with the same points that run the same way. This one is a Fix, the others are questions.
2. **Hidden**: the contour lies in the black, and the black stays black with it. A counter that is filled by mistake looks the same to a machine; when the contour stands clear of the edge and is not tiny, it is reported as a filled counter instead.
3. **Speck**: one or two contours smaller than 8 units of 1000 both ways in a glyph at least twenty times larger. In thin fonts the limit is half the size of the full stop.
4. In a variable font a contour counts only when it is so at both ends of every axis.

## When it does not apply

Glyphs with more than 40 contours are taken for patterns or pictures and left out.

## How to fix

Delete the extra contour in the source. In Glyphs, *Path > Tidy up Paths* removes some of them; a doubled contour is easiest to find by dragging one away.

## Example

| Glyph | |
|---|---|
| `H`: one contour | good |
| `H`: the same contour pasted twice | bad: looks right, cuts twice |
