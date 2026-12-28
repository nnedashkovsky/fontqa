---
id: source.font_info
title: Font info is filled in
summary: Names, units per em and vertical metrics are given and make sense.
category: S
level: designer
severity: medium
action: fix
applies: UFO 2 and UFO 3 sources, alone, in an archive or as masters of a designspace. Not finished fonts.
related: metrics.x_cap_height
---

## What it checks

In the font info of the source:

- **family and style name, units per em, ascender and descender** are filled in;
- **x-height and cap height** are filled in (a question, not an error);
- values that **cannot be right**: a descender above the baseline, a PostScript name with spaces, a positive slant, an italic without a slant angle, a height far outside the font.

## Why it matters

The compiler takes these values as they are. What is missing it guesses: the family is called Untitled, the line gets a default height. The font comes out, and the mistake shows up in a menu.

## How it is checked

`fontinfo.plist` is read as it is; nothing is compared with the drawing here. Whether the stated x-height is the drawn one is the question of another check.

## When it does not apply

Finished fonts: their names and metrics have checks of their own.

## How to fix

Fill in the values in Font Info of your editor.

## Example

| Font info | |
|---|---|
| Acme Sans, Regular, 1000, 750, −250 | good |
| no family name | bad: the font will be called Untitled |
| PostScript name `Acme Sans-Regular` | bad: a space is not allowed there |
