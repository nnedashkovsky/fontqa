---
id: layout.ligatures
title: Every ligature can appear, and is the right one
summary: No ligature stands behind a shorter one that takes its letters first, and none is made of other letters than its name says.
category: D
level: designer
severity: medium
action: fix
applies: Fonts and sources with ligatures.
related: layout.unreachable, layout.alternates
sources:
  - OpenType spec, GSUB ligature substitution | https://learn.microsoft.com/en-us/typography/opentype/spec/gsub#lookuptype-4-ligature-substitution-subtable
---

## What it checks

- **Ligatures that never apply**: the rule for `f f i` stands after the rule for `f f`, so the shorter one takes the letters first.
- **Ligatures of other letters**: `f` + `i` gives the glyph `f_l`.

## Why it matters

Of all ligatures that begin with one glyph, a shaping engine takes the first one that fits. A longer ligature behind a shorter one is drawn, exported and never seen: "office" shows `ff` + `i`.

A ligature mixed up with its neighbour puts a wrong letter into the text.

## How it is checked

1. The ligature lookups are read subtable by subtable, rule by rule. A rule is dead when an earlier rule of the same lookup begins with the same glyphs and is shorter.
2. Names are compared: `f_f_i`, `fi` and `uniFB01` tell their letters. Names that tell nothing are left out.

## When it does not apply

Fonts without ligatures. Rules in different lookups are not compared: there the order of features decides.

## How to fix

Put the longer ligature before the shorter one in the feature code. Most export tools sort the rules by length; tables put together by a script may not be sorted.

## Example

| Rules in their order | |
|---|---|
| `f f i` → `f_f_i`, `f f` → `f_f` | good |
| `f f` → `f_f`, `f f i` → `f_f_i` | bad: `f_f_i` never appears |
