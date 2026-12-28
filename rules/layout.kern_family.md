---
id: layout.kern_family
title: Kerning agrees across the family
summary: No pair that all other styles kern is left without kerning, kerned the other way or several times more in one style.
category: D
level: designer
severity: medium
action: fix
applies: Families with three or more static styles that have kerning; sources too.
related: layout.kern_shadowed, layout.features_family, vf.vs_static
sources:
  - OpenType spec, GPOS pair adjustment | https://learn.microsoft.com/en-us/typography/opentype/spec/gpos#lookup-type-2-pair-adjustment-positioning-subtable
---

## What it checks

How each style kerns the pairs people type, held against the other styles of the family:

- a pair **lost** in one style: the others have −104, −98, −95, this one 0, or the opposite sign;
- a pair kerned **several times more** than anywhere else;
- a style **without any kerning** in a family that has it.

## Why it matters

Kerning is copied from master to master, interpolated and cleaned up, and pairs get lost on the way. Nobody looks through 2,000 pairs in eight styles, so the hole after `Г` in the Light is found by a reader.

The check does not know how much kerning is right. It only knows what the family agrees on.

## How it is checked

1. Kerning is read as programs apply it: groups, exceptions and subtables in their order, in thousandths of the em. Compared are pairs of Latin, Cyrillic and Greek letters, figures and punctuation, some 270 characters; pairs of two scripts are left out.
2. The styles of one slope and width stand in a row from light to heavy. Three make a row. The styles of smaller rows (Regular, Italic, Bold, Bold Italic) are held against the whole family.
3. **Lost**: every other style has at least 25 in one direction (a project can set another limit), this one 5 or less, or the opposite sign. At the end of a row the step must be larger than any other step in it: kerning that fades with the weight is a design.
4. **Several times more**: 2.5 times the largest value of the others and 80 more.
5. The finding is a Fix when all others have 40 or more, otherwise a question. The pictures show the pair in this style and in its neighbours.

## When it does not apply

Families of one or two styles. Variable fonts: their kerning is held against the static fonts by [Named instances match the static fonts](https://nnedashkovsky.github.io/fontqa/rules/#vf.vs_static).

## How to fix

Copy the listed pairs into an edit tab of the style named, look at them next to the neighbouring styles, and set the value again. When a whole group of pairs is lost, check whether the letter still belongs to its kerning group in this master.

## Example

| Pair | Regular | Medium | Bold | |
|---|---|---|---|---|
| `Г,` | −104 | −100 | −96 | good |
| `Г,` | −104 | 0 | −96 | bad: a hole in the Medium |
