# Overview

This plugin records the Caldara-Iacoviello Geopolitical Risk Index (GPR)
into your deployment's lake: a monthly measure of adverse geopolitical
events and threats, counted in newspaper coverage, published by Dario
Caldara and Matteo Iacoviello. It reads the global Recent index, monthly
from January 1985, based 1985 to 2019 = 100.

## What it records

One dataset, `gpr_monthly`. Each row is one month's level, recorded as its
publishers' own figure:

- against your deployment's record for the index, `symbol: GPR@gpr`;
- the month, from its first day at midnight New York time to the next
  month's, its business date that first day;
- the level as the file states it, the shortest decimal that reads back as
  the publishers' value, with its base, 1985:2019=100;
- the publishers named, and their index as the rule;
- the time the publishers' file was last modified, as its published time.

Each row names the file it was read from, kept in the plugin's storage.

## How it reads

- **Once a day** it reads the publishers' file at matteoiacoviello.com. Once
  a file is recorded it asks only for a newer one, so an unchanged file is
  not read again.
- **Revisions.** The latest months are preliminary and can be revised,
  sometimes further back. When the file changes, only the months whose value
  changed are recorded, each as a new version of its row.
- **When asked.** A reader asking the lake for a month, a range or the
  latest is answered from the file.

## What it never does

- It mints no record: until your deployment holds the index's record, the
  levels wait (see Setup).
- It shows no level on its own pages, which show its connection and its
  dataset.
- It needs no key and no account.
