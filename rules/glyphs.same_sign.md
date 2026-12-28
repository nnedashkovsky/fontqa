---
id: glyphs.same_sign
title: A character is the same sign in every style
summary: No style has another sign in the place of a character than all the other styles have.
category: C
level: designer
severity: high
action: fix
applies: Families of three static styles or more, fonts and sources.
related: outline.other_style, glyphs.mixed_up, charset.family_same
sources:
  - Unicode, About the code charts (the shape of a character) | https://www.unicode.org/charts/About.html
---

## What it checks

Every character up to U+2BFF, in all styles that have it: how many contours the drawing has, where it begins and where it ends in height.

## Why it matters

A glyph pasted into the wrong slot of one master stays there for years, because nobody types ∏ or ° while drawing the Light Italic. The reader does: in that style 20° becomes 20ï.

## How it is checked

1. The styles of one slope and one width are compared with each other, a small family as a whole.
2. A drawing is reported when all the other styles have the same number of contours and this one has another number, and when its foot or its top is also more than 45/1000 em away from all of theirs. Two such signs together do not come from a weight or a slant.
3. When the drawing is that of another character of the same font, the finding names it.
4. In a family of three styles two witnesses are too few: there a finding needs the name of the other character.

It is a Fix when the other character is found or the sign stands more than 150/1000 em away. Otherwise it is a question.

## When it does not apply

Families whose styles are different drawings on purpose, such as ornaments or patterns: when a quarter of the signs differ, the family is left alone.

## How to fix

Open the glyph next to the same one in another style and put the right drawing in. In Glyphs, select the other master's layer and copy the shapes over.

## Example

| Style | U+00B0 ° | |
|---|---|---|
| Regular | a ring at the height of the capitals | good |
| Italic | the drawing of ï | bad: 20° is printed as 20ï |
