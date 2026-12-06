"""Write the sample data: two fictitious files in the publishers' layout.

Run by hand, from the repository's root, after a change to what the sample
holds:

    python tools/sample.py

It writes src/gpr/responses/data_gpr_export.dta, a Stata release 118 file
with the first sixteen variables of the publishers' file -- their names,
types (float32), formats and labels, in their order -- and 36 months,
January 2024 to December 2026, of made-up values; then
data_gpr_export_revised.dta, the same file with its last two months
revised; and index.json, the file's address mapped to each, with the
`Last-Modified` and ETag it is served with. No value is the publishers':
each is computed below, so the tests and sample data hold no author data.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from gpr import dta  # noqa: E402
from gpr.api import FILE  # noqa: E402

OUT = ROOT / "src" / "gpr" / "responses"
FIRST = "data_gpr_export.dta"
REVISED = "data_gpr_export_revised.dta"

#: The publishers' first sixteen variables: name, format and label.
VARIABLES = [
    dta.Variable("month", "%tm", "Date (year/month)"),
    dta.Variable("GPR", "%5.2fc", "Recent GPR (Index: 1985:2019=100)"),
    dta.Variable("GPRT", "%5.2fc", "Recent GPR Threats (Index: 1985:2019=100)"),
    dta.Variable("GPRA", "%5.2fc", "Recent GPR Acts (Index: 1985:2019=100)"),
    dta.Variable("GPRH", "%5.2fc", "Historical GPR (Index: 1900:2019=100)"),
    dta.Variable("GPRHT", "%5.2fc", "Historical GPR Threats (Index: 1900:2019=100)"),
    dta.Variable("GPRHA", "%5.2fc", "Historical GPR Acts (Index: 1900:2019=100)"),
    dta.Variable("SHARE_GPR", "%5.2fc", "Percent of Recent GPR Articles"),
    dta.Variable("N10", "%9.0g", "Number of articles (10 recent newspapers, 1985-)"),
    dta.Variable("SHARE_GPRH", "%5.2fc", "Percent of Historical GPR Articles"),
    dta.Variable("N3H", "%5.1f", "Number of articles (3 historical newspapers, 1900-)"),
    dta.Variable(
        "GPRH_NOEW", "%5.2fc", "Historical GPR Index including Excluded Words (1900-2019=100)"
    ),
    dta.Variable("GPR_NOEW", "%5.2fc", "Recent GPR Index including Excluded Words (1985-2019=100)"),
    dta.Variable(
        "GPRH_AND",
        "%5.2fc",
        "Historical GPR Index (broader search criteria) replacing N/2 with AND (1900-2019",
    ),
    dta.Variable(
        "GPR_AND",
        "%5.2fc",
        "Recent GPR Index (broader search criteria) replacing N/2 with AND (1985-2019=100",
    ),
    dta.Variable(
        "GPRH_BASIC",
        "%5.2fc",
        "Historical Basic GPR Index (narrow search criteria) (1900-2019=100)",
    ),
]
#: The months: January 2024 to December 2026, as Stata's %tm.
MONTHS = [float((2024 - 1960) * 12 + n) for n in range(36)]


def made_up(column: int, row: int, revised: bool) -> float:
    """A value no one published: a wave about a level, each column its own."""
    level = 100.0 + 8.0 * column
    value = level + 25.0 * math.sin(row / 3.0 + column) + 0.37 * row
    if revised and row >= len(MONTHS) - 2:
        value += 4.5 + column
    if column == 8:  # N10, a count of articles
        return float(round(4000 + 30 * value))
    return round(value, 5)


def rows(revised: bool) -> list[list[float | None]]:
    return [
        [month, *(made_up(c, r, revised) for c in range(1, len(VARIABLES)))]
        for r, month in enumerate(MONTHS)
    ]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / FIRST).write_bytes(dta.write(VARIABLES, rows(False), timestamp=" 1 Dec 2026 09:00"))
    (OUT / REVISED).write_bytes(dta.write(VARIABLES, rows(True), timestamp=" 4 Dec 2026 18:30"))
    index = {
        "about": "Fictitious files in the publishers' layout: no value is theirs.",
        "answers": {
            FILE: [
                {"file": FIRST, "last_modified": "Tue, 01 Dec 2026 14:00:00 GMT",
                 "etag": '"sample-1"'},
                {"file": REVISED, "last_modified": "Fri, 04 Dec 2026 23:43:42 GMT",
                 "etag": '"sample-2"'},
            ]
        },
    }  # fmt: skip
    (OUT / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    print(f"wrote {FIRST}, {REVISED} and index.json to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
