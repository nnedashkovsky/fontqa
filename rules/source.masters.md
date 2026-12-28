---
id: source.masters
title: Masters are compatible
summary: Every glyph is built the same way in every master.
category: S
level: designer
severity: high
action: fix
applies: Sets with a `.designspace`. Give the whole folder: the designspace names its masters by their place in it.
related: source.interpolation, source.designspace
---

## What it checks

For every glyph, compared with the default master:

- the same number of **contours**, with the same number and kinds of **points**, from the same start;
- the same **components** in the same order;
- the same **anchors**;
- the same **set of glyphs**.

## Why it matters

Interpolation goes point by point. With one point more in one master the glyph drops out of the variable font, or the build stops; without an anchor in one master the accent jumps.

## How it is checked

The outlines of the masters are compared as they are in the sources, layers used as masters included. The finding names the glyph, the master and the first difference.

## When it does not apply

Single sources without a designspace. A layer used as a master may hold a few glyphs only.

## How to fix

Open the glyph in both masters. Add or remove the point, put contours and components in the same order, set the same start point.

## Example

| Light | Bold | |
|---|---|---|
| 2 contours, 12 + 8 points | 2 contours, 12 + 8 points | good |
| 12 points | 13 points | bad: does not interpolate |
| a + acutecomb | acutecomb + a | bad: components in another order |
