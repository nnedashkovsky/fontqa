---
id: source.designspace
title: The designspace adds up
summary: A designspace can be built: axes, default master, files, instances.
category: S
level: designer
severity: high
action: fix
applies: Sets with a `.designspace`. Give the whole folder: the designspace names its masters by their place in it.
related: source.masters
---

## What it checks

- every axis has a four-letter tag and a default **between its ends**;
- a master stands **at the default** of all axes;
- masters and instances lie **on the axes**, no two masters at one place;
- the **files of the masters** are there and have the same units per em;
- every instance has a style name of its own.

## Why it matters

A variable font is counted from its default master. Without it, or with a place outside the axis, the build stops with a message that rarely says where to look.

## How it is checked

The `.designspace` is read with designspaceLib of fontTools; maps of the axes are applied before places are compared.

## When it does not apply

Single sources without a designspace.

## How to fix

Correct the axis, the master or the instance in the designspace.

## Example

| Axis wght 300–400–700 | |
|---|---|
| masters at 300, 400, 700 | good |
| masters at 300 and 700 | bad: nothing stands at the default 400 |
| an instance at 750 | bad: outside the axis |
