---
id: os2.decoration
title: Underline, strikeout and superscript have a size
summary: The thickness of underline and strikeout and the size of superscript and subscript are not zero.
category: F
level: engineer
severity: medium
action: confirm
applies: All built fonts.
related: metrics.family_vertical
sources:
  - OpenType spec, OS/2.yStrikeoutSize | https://learn.microsoft.com/en-us/typography/opentype/spec/os2#ystrikeoutsize
  - OpenType spec, OS/2.ySuperscriptXSize | https://learn.microsoft.com/en-us/typography/opentype/spec/os2#ysuperscriptxsize
  - OpenType spec, post.underlineThickness | https://learn.microsoft.com/en-us/typography/opentype/spec/post
---

## What it checks

Four measures an application takes from the font: the thickness of the underline (`post`) and of the strikeout (`OS/2`), and the size of artificial superscripts and subscripts (`OS/2`).

## Why it matters

When text is underlined, struck through or raised, programs draw the line and shrink the letters by these numbers. A zero means a line without thickness or letters without size: some programs draw nothing, others fall back to a guess.

## How it is checked

The four values are read; zero or less is reported.

## When it does not apply

Sources: the export fills the values in.

## How to fix

Set the values in the source (Glyphs: custom parameters such as `underlineThickness`, `strikeoutSize`), or remove the parameters so that the export takes its defaults. The thickness of the line is usually that of a thin horizontal stroke of the font.

## Example

| Value | |
|---|---|
| `yStrikeoutSize` 50 | good |
| `yStrikeoutSize` 0 | worth a look: struck text may show no line |
