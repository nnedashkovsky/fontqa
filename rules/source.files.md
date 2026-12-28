---
id: source.files
title: Every glyph has its file
summary: Every glyph the source lists has a file that can be read.
category: S
level: designer
severity: high
action: fix
applies: UFO 2 and UFO 3 sources, alone, in an archive or as masters of a designspace. Not finished fonts.
related: file.readable
---

## What it checks

A UFO is a folder: `contents.plist` lists the glyphs, and each has a `.glif` file. The check finds

- glyphs that are listed while their file is **not there**;
- files that are there but **damaged**;
- files **no glyph refers to** (harmless, named for information).

## Why it matters

An editor opens a source with a hole in it, often without a word, and the next save makes the loss final. It happens when a folder is synchronised or copied while the editor is still writing, or when a version-control merge goes wrong in one file.

## How it is checked

`contents.plist` of the default layer is compared with the folder, ignoring upper and lower case as some disks do. Every file is parsed as XML.

## When it does not apply

Finished fonts. Other layers are looked at only when a designspace uses them as a master.

## How to fix

Copy or export the source again. If the file is gone, take the glyph from the last good version. Leftover files can be deleted.

## Example

| contents.plist | Folder | |
|---|---|---|
| `A → A_.glif` | `A_.glif` | good |
| `B → B_.glif` | no such file | bad: B is lost in the next build |
| — | `C_.glif` | harmless: a leftover |
