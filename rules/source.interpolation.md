---
id: source.interpolation
title: Masters interpolate cleanly
summary: Masters that match point for point also give clean shapes in between.
category: S
level: designer
severity: low
action: confirm
applies: Sets with a `.designspace`. Give the whole folder: the designspace names its masters by their place in it.
related: source.masters, vf.interpolation
---

## What it checks

Glyphs that are compatible and still go wrong between the masters: contours that swap places, start points that turned, kinks, strokes that get thinner halfway.

## Why it matters

Such a glyph looks right in every master, and twisted or thin in Medium.

## How it is checked

With `varLib.interpolatable` of fontTools on the outlines of all masters. Glyphs made of components only are left out: their bases are looked at. In very large sources a sample of about 800 glyphs is checked, and the finding says so.

## When it does not apply

Single sources without a designspace, and glyphs that are not compatible: they are listed by the other check.

## How to fix

Look at the glyph halfway between the masters. Correct the order of the contours, the start point or the length of the handles. A warning about a shape you want is no error.

## Example

| Glyph | |
|---|---|
| the bowl keeps its weight halfway | good |
| the dots of ï change places on the way | look: contours in another order |
