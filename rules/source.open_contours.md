---
id: source.open_contours
title: Contours are closed
summary: No glyph has an open contour.
category: S
level: designer
severity: medium
action: fix
applies: UFO 2 and UFO 3 sources, alone, in an archive or as masters of a designspace. Not finished fonts.
related: outline.zero_length
---

## What it checks

Every contour is closed. If a large part of the glyphs is open, the source is taken for a drawing in single lines, and the finding is a question.

## Why it matters

A font has closed contours only. The compiler closes an open one with a straight line, which cuts a corner off the shape or adds one, or drops it.

## How it is checked

A contour that starts with a `move` point and has more than that point. The figure marks both ends. Single points are not contours: UFO 2 keeps anchors that way.

## When it does not apply

Finished fonts: their format has no open contours.

## How to fix

Close the contour, or delete the piece if it was left over from cutting.

## Example

| Contour | |
|---|---|
| closed | good |
| the ends are 2 units apart | bad: the build adds a short straight line |
