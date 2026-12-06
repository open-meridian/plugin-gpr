"""Read the publishers' live file by hand, to check the reader against it.

Run by hand, on a machine that reaches the site, never in CI:

    python tools/record.py /tmp/gpr

It downloads data_gpr_export.dta once, with the plugin's User-Agent, into
the directory given (never this repository: the publishers' data is not
committed), reads it with the plugin's reader, and prints its headers, its
release, its variables and the index's first and last months. The tests use
the fictitious files tools/sample.py writes.
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from gpr import dta  # noqa: E402
from gpr.api import FILE, USER_AGENT  # noqa: E402


def main(out: Path) -> None:
    if out.resolve().is_relative_to(ROOT):
        raise SystemExit("write it outside the repository: the publishers' data is not committed")
    out.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(FILE, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as answer:  # noqa: S310 - the publishers' address
        body = answer.read()
        print(f"Last-Modified: {answer.headers.get('Last-Modified')}")
        print(f"ETag: {answer.headers.get('ETag')}")
    (out / "data_gpr_export.dta").write_bytes(body)
    table = dta.read(body)
    levels = dta.levels(table)
    print(f"release {table.release}, {len(table.variables)} variables, {table.rows} rows")
    print("first variables:", ", ".join(v.name for v in table.variables[:16]))
    first, last = min(levels), max(levels)
    print(
        f"GPR: {len(levels)} months, {first:%Y-%m} {levels[first]} to {last:%Y-%m} {levels[last]}"
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]))
