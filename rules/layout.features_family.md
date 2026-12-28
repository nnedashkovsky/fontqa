---
id: layout.features_family
title: Every style has the same features
summary: A feature that most styles of the family have is in all of them.
category: D
level: designer
severity: medium
action: fix
applies: Families with three or more static styles; sources too.
related: layout.kern_family, layout.unreachable, tables.family_same
sources:
  - OpenType feature registry | https://learn.microsoft.com/en-us/typography/opentype/spec/featurelist
---

## What it checks

OpenType features (case-sensitive forms, small caps, figures, fractions, stylistic sets) that the other styles have and one style lacks.

## Why it matters

Text with a feature switched on is set in several styles at once. In the one without it, capitals keep the low hyphen, the figures of a table stop lining up, fractions fall apart. The document looks broken, and the cause is hard to see.

## How it is checked

1. The features of GSUB and GPOS are listed for every style.
2. Within a row of styles, a feature is missing when at least 60 % of the styles have it, and at least one of them has the same slope and width. Italics may have fewer features than uprights.
3. `aalt` is left out: its content follows from the other features.

## When it does not apply

Families of one or two styles, and variable fonts: they hold one set of features for all weights.

## How to fix

Add the feature to the style named. If the glyphs are there, the usual cause is a feature that was generated in one file only: update all features in every source and export again.

## Example

| Style | Features | |
|---|---|---|
| Regular | case, frac, kern, tnum | good |
| Bold | frac, kern, tnum | bad: no `case` |
