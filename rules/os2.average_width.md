---
id: os2.average_width
title: The average width is that of the glyphs
summary: xAvgCharWidth is close to the average the glyphs give.
category: F
level: engineer
severity: low
action: confirm
applies: All built fonts.
related: post.fixed_pitch
sources:
  - OpenType spec, OS/2.xAvgCharWidth | https://learn.microsoft.com/en-us/typography/opentype/spec/os2#xavgcharwidth
---

## What it checks

Whether the number stored in `OS/2.xAvgCharWidth` fits the glyphs of the font.

## Why it matters

Windows programs take it for the width of columns, tabs and text fields before any letter is measured. A number four times too large makes a dialog or a table column far too wide.

## How it is checked

1. The average of all advance widths that are not zero is calculated (`OS/2` version 3 and later).
2. The old formula, a weighted average of a–z and the space, is accepted too, whatever the version.
3. A number more than 40 % away from both is a question. Smaller differences are common and do no harm.

## When it does not apply

Sources: the number is calculated at export.

## How to fix

Remove the custom value from the source and let the export calculate it.

## Example

| Stored | The glyphs give | |
|---|---|---|
| 560 | 551 | good |
| 3018 | 751 | worth a look |
