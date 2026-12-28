---
id: vf.axes
title: The axes are within their limits
summary: Registered axes stay in the range OpenType gives them, the default lies between the ends, every axis changes something.
category: G
level: engineer
severity: medium
action: fix
applies: Variable fonts.
related: vf.stat, vf.default_instance, vf.instance_names
sources:
  - OpenType spec, design-variation axis tag registry | https://learn.microsoft.com/en-us/typography/opentype/spec/dvaraxisreg
  - OpenType spec, fvar table | https://learn.microsoft.com/en-us/typography/opentype/spec/fvar
---

## What it checks

The axes in `fvar`: their ends, their default and their tags.

## Why it matters

CSS and applications know what the registered axes mean: `wght` is a weight from 1 to 1000. Values outside are clipped or refused, so the heavy end of an axis that goes to 1500 cannot be reached. An axis whose ends are equal shows a slider that does nothing.

## How it is checked

1. Limits of the registered axes: `wght` 1–1000, `wdth` above 0, `ital` 0–1, `slnt` −90…90, `opsz` above 0. A value outside is a Fix, and so is a default that does not lie between the ends.
2. An axis with one value is a question.
3. A foundry's own axis needs a tag that begins with a capital and has only capitals and digits (`GRAD`, `XTRA`); lower-case tags are kept for the registry. A question.

## When it does not apply

Static fonts.

## How to fix

Correct the axis locations of the masters and the instances in the source. If the design scale is another one, keep it inside and map it to the outer scale (axis mappings, `avar`).

## Example

| Axis | |
|---|---|
| `wght` 100…900, default 400 | good |
| `wght` 0…1500 | bad: CSS stops at 1000 |
