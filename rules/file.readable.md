---
id: file.readable
title: Every file opens as a font
summary: Every file with a font's name can be opened and its tables read.
category: A
level: designer
severity: high
action: fix
applies: All files (TTF, OTF, WOFF, WOFF2).
related: sfnt.header, sfnt.required_tables, external.ots
sources:
  - OpenType spec, font file organization | https://learn.microsoft.com/en-us/typography/opentype/spec/otff
---

## What it checks

Every file in the delivery opens as a font. A file that does not is named here, at both levels.

## Why it matters

A damaged file cannot be examined by any other check, so without this finding a report could look clean only because the font was skipped. The person who receives the file cannot install it either.

Most often the font itself is fine and the copy is not: a download that was cut off, a cloud folder that has not finished syncing, an error page saved under the font's name.

## How it is checked

The file is opened and its tables are read. If that fails, the first bytes are looked at, and the finding says what the file is when they give it away: an empty file, a web page, a ZIP archive, a PDF, a font collection. Otherwise it gives the error of the font library. At the Engineer level the *sfnt* checks add what exactly is wrong inside.

## When it does not apply

Never: it runs on every file.

## How to fix

Copy the file again from the original, or export the font again. If the finding names another format, unpack the archive or repeat the download.

## Example

| File | Finding |
|---|---|
| Sans-Bold.otf, 0 bytes | it is an empty file |
| Sans-Bold.woff2, saved from a dead link | it is a web page or XML file, not a font |
| Sans-Bold.ttf, cut off | the file cannot be read as a font |
