---
id: source.unicodes
title: One glyph for one character
summary: No character leads to two glyphs.
category: S
level: designer
severity: high
action: fix
applies: UFO 2 and UFO 3 sources, alone, in an archive or as masters of a designspace. Not finished fonts.
related: layout.unreachable
---

## What it checks

No Unicode value is given to more than one exported glyph.

## Why it matters

A character can lead to one glyph only. The compiler takes one of the two, and which one may change from build to build.

## How it is checked

The Unicode values of all exported glyphs are collected. One glyph with several values is fine.

## When it does not apply

Finished fonts: their character map cannot hold two glyphs for one character.

## How to fix

Take the value away from the glyph that should not have it. An alternate form has no value: it is reached through a feature.

## Example

| Glyphs | |
|---|---|
| `space` U+0020, U+00A0 | good: one glyph, two characters |
| `dotlessj` U+0237, `jdotless` U+0237 | bad: only one of them can be typed |
