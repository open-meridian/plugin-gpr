"""The reader of Stata's `.dta` files, releases 118 and 119, with the
standard library: the index found by its name, Stata's missing values no
row, another release refused with its reason, and each float32 recorded as
the shortest decimal that reads back as it."""

from __future__ import annotations

import struct
from datetime import date
from decimal import Decimal
from importlib import resources

import pytest

from gpr import dta

#: The variables of the files committed with the plugin, in the publisher's order.
SAMPLE = resources.files("gpr").joinpath("responses", "data_gpr_export.dta")


def _f32(value: float) -> float:
    return float(struct.unpack("<f", struct.pack("<f", value))[0])


def _months(*pairs: tuple[str, float | None]) -> list[list[float | None]]:
    """Rows of (month, GPR), the month as Stata's %tm: months since 1960-01."""
    rows: list[list[float | None]] = []
    for month, value in pairs:
        year, number = (int(p) for p in month.split("-"))
        rows.append([float((year - 1960) * 12 + number - 1), value])
    return rows


TWO = [dta.Variable("month", "%tm", "Date (year/month)"), dta.Variable("GPR", "%5.2fc", "Recent")]


def test_the_sample_is_read_by_name() -> None:
    table = dta.read(SAMPLE.read_bytes())
    assert table.release == 118
    assert [v.name for v in table.variables][:3] == ["month", "GPR", "GPRT"]
    assert len(table.variables) == 16 and table.rows == 36
    levels = dta.levels(table)
    assert min(levels) == date(2024, 1, 1) and max(levels) == date(2026, 12, 1)
    assert all(isinstance(v, Decimal) for v in levels.values())


def test_the_index_is_found_by_name_not_position() -> None:
    moved = [dta.Variable("N10", "%9.0g", "Articles"), TWO[1], TWO[0]]
    rows = [[42.0, row[1], row[0]] for row in _months(("2025-03", 101.5))]
    table = dta.read(dta.write(moved, rows))
    assert dta.levels(table) == {date(2025, 3, 1): Decimal("101.5")}


def test_a_missing_value_is_no_row() -> None:
    rows = _months(("1984-12", None), ("1985-01", 87.25), ("1985-02", None))
    levels = dta.levels(dta.read(dta.write(TWO, rows)))
    assert levels == {date(1985, 1, 1): Decimal("87.25")}


def test_a_release_119_file_is_read_big_endian_too() -> None:
    body = dta.write(TWO, _months(("2026-11", 156.36935424804688)), release=119, byteorder="MSF")
    table = dta.read(body)
    assert table.release == 119
    assert dta.levels(table) == {date(2026, 11, 1): Decimal("156.36935")}


def test_release_117_is_refused_with_its_reason() -> None:
    body = dta.write(TWO, _months(("2026-11", 150.0)))
    older = body.replace(b"<release>118</release>", b"<release>117</release>", 1)
    with pytest.raises(dta.Refused, match="release 117.*118 or 119"):
        dta.read(older)


def test_a_file_without_the_index_is_refused() -> None:
    body = dta.write(
        [TWO[0], dta.Variable("GPRH", "%5.2fc", "Historical")], _months(("2026-11", 1.0))
    )
    with pytest.raises(dta.Refused, match="no GPR column"):
        dta.levels(dta.read(body))


def test_what_is_not_a_dta_file_is_refused() -> None:
    with pytest.raises(dta.Refused, match="not a Stata"):
        dta.read(b"<html>moved</html>")
    with pytest.raises(dta.Refused, match="ends early"):
        dta.read(dta.write(TWO, _months(("2026-11", 1.0)))[:-40])


def test_a_float32_is_its_shortest_decimal() -> None:
    assert dta.shortest(156.36935424804688) == Decimal("156.36935")
    assert dta.shortest(_f32(100.0)) == Decimal("100")
    assert dta.shortest(_f32(87.25)) == Decimal("87.25")
    for value in (0.1, 123.456, 345.6789, 1e-3):
        held = _f32(value)
        decimal = dta.shortest(held)
        assert _f32(float(decimal)) == held and "E" not in str(decimal)
