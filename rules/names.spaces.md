---
id: names.spaces
title: Names have no stray spaces
summary: No double, leading, trailing or invisible spaces in the menu names, and one spelling for one family.
category: F
level: engineer
severity: high
action: fix
applies: OTF and TTF fonts.
related: names.family_consistent, names.unique, names.ribbi
sources:
  - OpenType spec, name table | https://learn.microsoft.com/en-us/typography/opentype/spec/name
---

## What it checks

The names that menus show (IDs 1, 2, 4, 16, 17, 21, 22) in Windows English:

- a space at the start or at the end;
- two spaces in a row;
- characters nobody sees: no-break space, zero-width space, line break.

Also whether one family is spelled in two ways that differ only in spaces, hyphens or capitals.

## Why it matters

Menus group styles by the exact text of the family name. `Acme Sans` and `Acme Sans ` (with a space) are two families that look like one: the Bold stands apart, and the button B finds no partner. Such a space comes from a pasted text and cannot be seen in the font editor.

## How it is checked

1. Each name is looked through for the cases above; the report shows them with `␣` for a space and `⍽` for a character that cannot be seen.
2. Family names of the whole delivery are compared without spaces, hyphens and case. Two spellings of one name are a question.

## When it does not apply

Web fonts: their names are not shown in menus.

## How to fix

Correct the name in the source and export every style again. Delete the font from the system before you install the corrected one: old names stay in caches.

## Example

| Name ID 1 | |
|---|---|
| `Acme Sans` | good |
| `Acme␣␣Sans` | bad: a second family in the menu |
