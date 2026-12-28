---
id: post.fixed_pitch
title: The monospaced flag tells the truth
summary: isFixedPitch and PANOSE say “monospaced” when the letters have one width, and only then.
category: F
level: engineer
severity: medium
action: confirm
applies: All built fonts with twenty letters and figures or more.
related: glyphs.tabular, os2.average_width
sources:
  - OpenType spec, post.isFixedPitch | https://learn.microsoft.com/en-us/typography/opentype/spec/post
  - OpenType spec, OS/2 PANOSE | https://learn.microsoft.com/en-us/typography/opentype/spec/os2#panose
---

## What it checks

Two places of a font say whether it is monospaced: `isFixedPitch` in `post` and the proportion number of PANOSE in `OS/2` (9 means monospaced). The check holds them against the widths of the letters.

## Why it matters

Code editors, terminals and the Windows console list only fonts that are marked as monospaced: without the mark a font for code cannot be chosen. A proportional font with the mark is set in cells of one width, and its letters fall apart.

## How it is checked

1. The most common width among letters and figures is counted. 95 % and more: the font is monospaced. Less than 80 %: it is proportional. In between nothing is said.
2. `isFixedPitch` that says the opposite is reported.
3. PANOSE is compared for Latin text fonts only (family kind 2). A proportion of 0 means "any" and is fine.

## When it does not apply

Sources, and fonts with fewer than twenty letters and figures.

## How to fix

In Glyphs, set the custom parameter `isFixedPitch` and the PANOSE proportion; in other tools set `post.isFixedPitch` and the fourth PANOSE number.

## Example

| Font | isFixedPitch | |
|---|---|---|
| every letter 600 wide | 1 | good |
| every letter 600 wide | 0 | worth a look: missing from the list of a code editor |
