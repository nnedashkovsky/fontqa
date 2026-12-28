---
id: source.kerning
title: Kerning names glyphs that are there
summary: Kerning pairs and groups name glyphs of the source, each in one group on a side.
category: S
level: designer
severity: low
action: confirm
applies: UFO 2 and UFO 3 sources, alone, in an archive or as masters of a designspace. Not finished fonts.
related: layout.kern_shadowed, source.features
---

## What it checks

- a glyph **in two kerning groups** of the same side;
- **pairs** with a glyph or a group that is not in the source;
- **groups** that list glyphs the source does not have.

## Why it matters

A glyph in two groups gets the value of one of them, and nobody can say which. Pairs with lost glyphs are dropped in silence: harmless if the glyph was deleted on purpose, lost work if it was renamed.

## How it is checked

`kerning.plist` against `groups.plist` and the glyphs. In UFO 3 the groups of a side are those called `public.kern1.` and `public.kern2.`; in UFO 2 those the pairs use.

## When it does not apply

Finished fonts: whether their kerning applies is the question of another check. Sources without kerning pass.

## How to fix

Leave the glyph in one group. For a renamed glyph, rename it in the kerning too; delete what is really gone.

## Example

| Left groups | |
|---|---|
| O: O, Q, C | good |
| O: O, Q and Round: O, D | bad: which value does O get? |
