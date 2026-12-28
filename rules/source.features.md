---
id: source.features
title: Feature code compiles
summary: The feature code compiles with its includes, the kerning and the marks.
category: S
level: designer
severity: high
action: fix
applies: UFO 2 and UFO 3 sources, alone, in an archive or as masters of a designspace. Not finished fonts.
related: layout.unreachable, source.kerning
---

## What it checks

`features.fea` is compiled together with everything it includes, and with the kerning and the marks that come from the pairs and anchors of the source.

## Why it matters

The first error stops the build, or the font comes out without any of its features. The usual reasons: a glyph was renamed or deleted and its name stayed in a feature, or an included file did not travel with the source.

## How it is checked

With feaLib of fontTools, the compiler behind fontmake and the exporters of RoboFont. The finding names the file and the line. An `include` is looked for beside the `.ufo`, then inside it. Two dialects do not compile here although their own program reads them: tokens of Glyphs (`$[…]`) and classes that live in `groups.plist` (old FontLab).

When the code does not compile, the scratch font is built without it, and checks that depend on features are left out.

## When it does not apply

Finished fonts, and sources without feature code.

## How to fix

Correct the line the finding names. For a name that is not in the source, add the glyph or take the name out of the feature. For a missing include, give the whole folder and not the `.ufo` alone.

## Example

| Code | |
|---|---|
| `sub a by a.ss01;` and both glyphs are there | good |
| `sub a by a.ss01;` without `a.ss01` | bad: the build stops here |
| `include(../features/kern.fea);` without the file | bad: the features are not complete |
