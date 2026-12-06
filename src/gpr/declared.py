"""What this version declares beside its role, `data`, built from code and
used twice: `__main__` registers with it, and `meridian plugin upload` reads
it from the built image (pyproject.toml's `[tool.meridian] declaration`).

**The catalogue: one dataset, `gpr_monthly`.** The Caldara-Iacoviello
global Geopolitical Risk Index (the Recent index, from 1985), one level a
month, recorded as its publishers' figure, a `DerivedSeries`, against the
index's record:

- `vendor` its publishers, Dario Caldara and Matteo Iacoviello, at
  matteoiacoviello.com; no aggregator;
- `modes`: pushed as each month's file changes, and pulled when a reader
  wants a month;
- `cadence` a month, in seconds: the publishers update the file at the
  beginning of each month;
- `history` from January 1985, when the index begins, in days to this
  version's release;
- its day New York's: a month runs from its first day's midnight there;
  no calendar, no venue;
- its terms and the citation the publishers ask for in plain words
  (`TERMS`), and no licence declared: a deployment admin sets the licence
  on the Data sources page;
- a gap asked again (`gap_recovery` `backfill`): the file holds every
  month.

**Storage:** each file read, as received (raw.py), archivable, ten years by
default.
"""

from __future__ import annotations

from datetime import date

from meridian import DatasetDeclaration
from meridian.declaration import RecordKind

from .raw import DEFAULT_WINDOW_DAYS, RESPONSES

GPR_MONTHLY = "gpr_monthly"
KEYS = (GPR_MONTHLY,)

VENDOR = "Dario Caldara and Matteo Iacoviello (matteoiacoviello.com)"
DERIVED = "meridian.v1.DerivedSeries"
#: A month, in seconds: the file changes at the beginning of each month.
CADENCE = 2_592_000
#: The Recent index, from January 1985, to this version's release.
HISTORY = (date(2026, 12, 5) - date(1985, 1, 1)).days
DAY_TIME_ZONE = "America/New_York"

#: The publishers' terms and the citation they ask for, as docs/terms.md says them.
TERMS = (
    "The Caldara-Iacoviello Geopolitical Risk Index, from matteoiacoviello.com: free, no key. "
    "The site's material is open access under a Creative Commons BY licence: use, distribution "
    "and reproduction are permitted with the source and authors credited. Cite: Caldara, Dario "
    'and Matteo Iacoviello (2022), "Measuring Geopolitical Risk," American Economic Review, '
    '112(4), pp. 1194-1225; and "Data downloaded from https://www.matteoiacoviello.com/gpr.htm '
    'on <date>". The latest months are preliminary and revised. Not affiliated with or '
    "endorsed by the authors or the Federal Reserve Board."
)

CATALOGUE = [
    DatasetDeclaration(
        key=GPR_MONTHLY,
        vendor=VENDOR,
        data_types=[DERIVED],
        modes=["push", "pull"],
        cadence=CADENCE,
        history=HISTORY,
        terms_and_pricing=TERMS,
        gap_recovery="backfill",
        day_time_zone=DAY_TIME_ZONE,
    )
]

RESPONSES_KIND = RecordKind(RESPONSES, "Raw responses", window_days=DEFAULT_WINDOW_DAYS)
