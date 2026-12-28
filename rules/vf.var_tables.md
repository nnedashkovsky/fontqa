---
id: vf.var_tables
title: Variation tables for metrics
summary: A variable font has an HVAR table, and the widths in it are those of the outlines; missing side-bearing maps and VVAR are noted.
category: G
level: engineer
severity: low
action: ok
applies: All variable fonts.
related: vf.vs_static
sources:
  - OpenType spec, HVAR | https://learn.microsoft.com/en-us/typography/opentype/spec/hvar
  - OpenType spec, VVAR | https://learn.microsoft.com/en-us/typography/opentype/spec/vvar
---

## What it checks

In a variable font, widths and side bearings change along the axes. The `HVAR` table stores these changes directly, so apps can get a glyph's width at any position without computing its outline. The check notes:

- widths in `HVAR` that are not those of the outlines (`gvar`) → **high, Fix**;
- a TrueType variable font without `HVAR` → **medium, Confirm**;
- `HVAR` with advance widths only, without left/right side-bearing maps → **Harmless**;
- vertical metrics (`vmtx`) without `VVAR` → **Harmless**.

## Why it matters

The same width is stored twice, in `HVAR` and in `gvar`. Where the two differ, one program sets the line by the first and draws the letters by the second: letters collide, and only in some programs.

Without `HVAR`, every app that needs a width at a non-default position — that is, for every line of text — has to interpolate the outline first. Text layout becomes slower, and some apps compute widths differently from others, so lines can break differently. `HVAR` is recommended by the specification for every variable font.

The side-bearing maps and `VVAR` are recommended too, but their absence rarely shows — hence **Harmless**.

## How it is checked

Reads which of `gvar`, `HVAR`, `vmtx`, `VVAR` the font has, and whether `HVAR` contains side-bearing maps.

In TrueType fonts the change of every width at the ends of each axis is calculated from both tables; a difference of more than 2 units is reported. Fonts with more than 4,000 glyphs are looked at in samples.

## When it does not apply

Static fonts.

## How to fix

Let the export build `HVAR` (and `VVAR` for fonts with vertical metrics). Current versions of the common editors do this by default; a missing `HVAR` usually means an old export pipeline or a post-processing step that dropped it.

## Example

| Font | HVAR | LSB/RSB maps | |
|---|---|---|---|
| AcmeSansVF.ttf | yes | yes | good |
| AcmeSansVF.ttf | yes | no | harmless |
| AcmeSansVF.ttf | no | — | Confirm: widths come from outlines only |
| AcmeSansVF.ttf | `n` +0, outline +120 | — | bad: letters collide in the heavy end |
