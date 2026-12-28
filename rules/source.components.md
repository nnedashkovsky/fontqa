---
id: source.components
title: Components have their base glyphs
summary: Every component refers to a glyph that is there.
category: S
level: designer
severity: high
action: fix
applies: UFO 2 and UFO 3 sources, alone, in an archive or as masters of a designspace. Not finished fonts.
related: glyphs.empty_mapped
---

## What it checks

- a component whose **base glyph is not in the source**;
- glyphs whose components lead **back to themselves**.

## Why it matters

A component without its base draws nothing. The accented letter keeps its width and its code, but the accent is gone, and nothing in the build says so.

## How it is checked

The bases of all components are looked up in the default layer; chains are followed to the end.

## When it does not apply

Finished fonts. A base that is not exported (`public.skipExportGlyphs`) is fine: it is drawn into the glyphs that use it.

## How to fix

Add the base glyph, or replace the component. The usual reason is a renamed accent.

## Example

| Glyph | Components | |
|---|---|---|
| aacute | a, acutecomb | good |
| aacute | a, acute.alt, and acute.alt is not in the source | bad: the letter has no accent |
