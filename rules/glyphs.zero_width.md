---
id: glyphs.zero_width
title: Letters have an advance width that fits them
summary: No letter, figure or sign with a drawing has the width 0, and none has a width far beyond its drawing.
category: C
level: designer
severity: high
action: fix
applies: All fonts and sources.
related: glyphs.mark_widths, glyphs.spaces
sources:
  - OpenType spec, hmtx table | https://learn.microsoft.com/en-us/typography/opentype/spec/hmtx
---

## What it checks

Letters, figures, punctuation and symbols that have an outline but no advance width, and glyphs whose advance width leaves more than two ems empty beside the drawing.

## Why it matters

The advance width tells where the next letter begins. Without one the next letter is printed on top of this one. It happens when metrics are copied between glyphs, or when a script that sets combining marks to zero takes a letter along.

A width that ran off does the opposite: after the accent `´` comes a hole as wide as a word. A formula in a metrics key that adds instead of subtracting is enough. The drawing itself looks fine in the editor.

## How it is checked

1. Encoded glyphs with a drawing and the advance width 0 are collected.
2. Combining marks, modifier letters and characters that have no width by nature are left out: joining Hangul vowels and finals, Arabic presentation forms of marks, the paragraphos. So is a glyph that a combining mark uses too.
3. Letters, figures and signs of the basic keyboard are a Fix; when only rare signs are found, it is a question.
4. Every glyph wider than two ems is held against its outline. More than two ems of empty space on one side is a Fix. When more than a tenth of the glyphs are like that, the font means it.

## When it does not apply

Combining marks: they are zero-width on purpose, and [Combining marks have no width](https://nnedashkovsky.github.io/fontqa/rules/#glyphs.mark_widths) looks at them.

## How to fix

Give the glyph its width again. In Glyphs, check that its metrics keys do not point to a mark.

## Example

| Glyph | Width | |
|---|---|---|
| `и` | 560 | good |
| `и` | 0 | bad: the next letter lands on it |
| `´` | 13133 | bad: thirteen ems of nothing after an accent |
