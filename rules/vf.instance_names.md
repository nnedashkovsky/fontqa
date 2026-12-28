---
id: vf.instance_names
title: Named instances have names of their own and stand where the names say
summary: No two named instances share a style name or a PostScript name, and a Bold stands at 700.
category: G
level: engineer
severity: medium
action: fix
applies: Installable variable fonts (outside a Web folder).
related: vf.default_instance, names.unique
sources:
  - OpenType spec, fvar instance records | https://learn.microsoft.com/en-us/typography/opentype/spec/fvar#instancerecord
---

## What it checks

Every named instance of a variable font has a style name and, optionally, a PostScript name. Within one font, both must be unique.

On a weight axis with the Regular at 400, the check also looks whether each instance stands at the weight its name means: Light 300, Medium 500, Bold 700.

## Why it matters

Font menus list instances by name: a duplicate appears twice, and only one of the two can be told apart by trying. Documents store the instance by name, so a document set in one "Bold" may open in the other. Duplicate PostScript names confuse PDF export and print.

CSS and Office ask for a weight by number. When the instance called Bold stands at 600, `font-weight: 700` shows something heavier than the Bold of the menu.

## How it is checked

The style names of all named instances are counted, and so are their PostScript names (where given). Any name used more than once is reported, separately for style names and PostScript names.

The weight word of an instance name is compared with its place on `wght`; 100 and more is a question. When the Regular is not at 400, or more than half of the instances are off, the axis has a scale of its own, and nothing is said.

## When it does not apply

- Static fonts.
- Variable web fonts.

## How to fix

Rename the duplicate instances in the source. In Glyphs, Font Info → Exports: check instance names, and that each has its own PostScript name if set by hand. To bring names and numbers together, move the instance or map the axis (axis mappings, `avar`).

## Example

| Instance | Coordinates | Name | |
|---|---|---|---|
| 1 | wght 700, wdth 100 | Bold | |
| 2 | wght 700, wdth 75 | Bold | bad: should be "Condensed Bold" |
| 3 | wght 600, wdth 100 | Bold | worth a look: CSS expects 700 |
