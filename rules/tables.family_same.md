---
id: tables.family_same
title: Every style is built the same way
summary: Hinting, layout tables, the legacy kern table and units per em are the same in all styles of one format.
category: F
level: engineer
severity: low
action: confirm
applies: Families with three or more static fonts of one format.
related: layout.features_family, metrics.family_vertical, tables.hinting
sources:
  - OpenType spec, font tables | https://learn.microsoft.com/en-us/typography/opentype/spec/otff#font-tables
---

## What it checks

Whether one style of a family has a table the others lack, or lacks one they have: hinting (`fpgm`, `prep`, `cvt`), `GSUB`, `GPOS`, `GDEF`, `kern`, `gasp`, `meta`, `STAT`, `BASE`, vertical metrics. Also whether units per em agree.

## Why it matters

Styles exported in one go have the same tables. A style that differs was exported at another time, with other settings or from another source. Without hinting it looks rougher than its neighbours on Windows; without a layout table it has no kerning or no features.

## How it is checked

1. Fonts of one format (static OTF or TTF) are compared with each other.
2. A part that at most a third of the styles have, or lack, is reported with their names.
3. Units per em are compared with the value most styles have.

## When it does not apply

Families of one or two styles; variable fonts.

## How to fix

Export the style named again with the settings of the others.

## Example

| Style | Hinting | |
|---|---|---|
| Regular, Medium, Black | yes | good |
| Bold | no | worth a look: another export |
