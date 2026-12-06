"""Stata's `.dta` files, releases 118 and 119, read with the standard
library (`struct`): the publisher's file is one, and its `.xls` twin would
need a dependency.

A file of either release is a header (its release, byte order, number of
variables `K` and observations `N`), a map of where each section starts,
then the variables' types, names, formats and labels, and the data: `N`
rows of fixed width. Release 119 differs only in `K` and the sort list,
written in four bytes rather than two.

Only what the index needs is read: the `month` column (Stata's `%tm`,
months since January 1960) and the `GPR` column, each **found by its name,
never its position**. A value Stata holds as missing is no row, never a
zero. Each float32 the file holds becomes the shortest decimal that reads
back as the same float32 (`shortest`), so `156.36935424804688` is recorded
as `156.36935`. A file of another release, or without a `GPR` column, is
refused with its reason (`Refused`), and nothing is read from it.

`write` lays out a release 118 or 119 file of float32 columns: the sample
data's files (`tools/sample.py`) and the tests' are written with it.
"""

from __future__ import annotations

import math
import struct
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

#: The releases read.
RELEASES = (118, 119)
#: The index's column, and the month's.
INDEX = "GPR"
MONTH = "month"

#: Each numeric type's code, as release 117 and later write it, with its
#: struct format, its width, and the least value Stata holds as missing.
_FLOAT, _DOUBLE, _LONG, _INT, _BYTE = 65527, 65526, 65528, 65529, 65530
_NUMERIC: dict[int, tuple[str, int, float]] = {
    _DOUBLE: ("d", 8, 2.0**1023),
    _FLOAT: ("f", 4, 2.0**127),
    _LONG: ("i", 4, 2147483621),
    _INT: ("h", 2, 32741),
    _BYTE: ("b", 1, 101),
}
#: A long string's reference, stored in the data as eight bytes.
_STRL = 32768
#: The widths of a name, a format and a label, in releases 118 and 119.
_NAME, _FORMAT, _LABEL = 129, 57, 321


class Refused(Exception):  # noqa: N818 - what a file is
    """A file that is not read, with why: not a `.dta` file, another
    release, cut short, or without the index's column."""


@dataclass(frozen=True)
class Variable:
    """One variable as the file names it: its name, display format and label."""

    name: str
    format: str = ""
    label: str = ""
    type: int = _FLOAT


@dataclass(frozen=True)
class Table:
    """A file's variables and its data, read lazily by column."""

    release: int
    variables: tuple[Variable, ...]
    rows: int
    order: str
    data: bytes
    width: int
    offsets: tuple[int, ...]

    def column(self, name: str) -> list[float | None]:
        """A numeric column's values by row, None where Stata holds a missing
        value; Refused where no column is named so, or it is not numeric."""
        named = [i for i, held in enumerate(self.variables) if held.name == name]
        if not named:
            raise Refused(f"the file holds no {name} column")
        index = named[0]
        variable = self.variables[index]
        if variable.type not in _NUMERIC:
            raise Refused(f"its {name} column is not a number")
        code, size, missing = _NUMERIC[variable.type]
        unpack = struct.Struct(self.order + code).unpack_from
        at = self.offsets[index]
        held: list[float | None] = []
        for row in range(self.rows):
            (value,) = unpack(self.data, row * self.width + at)
            held.append(None if math.isnan(value) or value >= missing else float(value))
        return held


def _tag(body: bytes, at: int, tag: bytes) -> int:
    """Where `tag`'s content starts, given that it opens at `at`."""
    if body[at : at + len(tag)] != tag:
        raise Refused(f"the file does not hold {tag.decode()} where its map says")
    return at + len(tag)


def _text(raw: bytes) -> str:
    return raw.split(b"\0", 1)[0].decode("utf-8", errors="replace")


def read(body: bytes) -> Table:
    """A file's variables and data; Refused where it is not a release 118 or
    119 file, or ends before its data does."""
    if not body.startswith(b"<stata_dta><header><release>"):
        raise Refused("not a Stata .dta file of release 117 or later")
    at = len(b"<stata_dta><header><release>")
    said = body[at : at + 3]
    release = int(said) if said.isdigit() else 0
    if release not in RELEASES:
        shown = said.decode("ascii", errors="replace")
        raise Refused(f"release {shown}: only releases 118 or 119 are read")
    try:
        return _read(body, release)
    except (struct.error, IndexError, ValueError) as short:
        raise Refused(f"the file ends early or is malformed: {short}") from short


def _read(body: bytes, release: int) -> Table:
    at = body.index(b"<byteorder>") + len(b"<byteorder>")
    order = {b"LSF": "<", b"MSF": ">"}.get(body[at : at + 3])
    if order is None:
        raise Refused("its byte order is neither LSF nor MSF")
    count = "I" if release == 119 else "H"
    at = body.index(b"<K>") + 3
    (k,) = struct.unpack_from(order + count, body, at)
    at = body.index(b"<N>") + 3
    (n,) = struct.unpack_from(order + "Q", body, at)
    at = _tag(body, body.index(b"<map>"), b"<map>")
    places = struct.unpack_from(order + "14Q", body, at)
    if places[-1] > len(body):
        raise Refused(f"the file ends early: {len(body)} bytes of {places[-1]}")
    at = _tag(body, places[2], b"<variable_types>")
    types = struct.unpack_from(order + f"{k}H", body, at)
    at = _tag(body, places[3], b"<varnames>")
    names = [_text(body[at + i * _NAME : at + (i + 1) * _NAME]) for i in range(k)]
    at = _tag(body, places[5], b"<formats>")
    formats = [_text(body[at + i * _FORMAT : at + (i + 1) * _FORMAT]) for i in range(k)]
    at = _tag(body, places[7], b"<variable_labels>")
    labels = [_text(body[at + i * _LABEL : at + (i + 1) * _LABEL]) for i in range(k)]
    offsets, width = [], 0
    for code in types:
        offsets.append(width)
        if code in _NUMERIC:
            width += _NUMERIC[code][1]
        elif code == _STRL:
            width += 8
        elif 1 <= code <= 2045:
            width += code
        else:
            raise Refused(f"a variable's type, {code}, is not one release {release} writes")
    at = _tag(body, places[9], b"<data>")
    if at + n * width > len(body):
        raise Refused(f"the file ends early: its data holds fewer than {n} rows")
    variables = tuple(Variable(*held) for held in zip(names, formats, labels, types, strict=True))
    return Table(release, variables, n, order, body[at : at + n * width], width, tuple(offsets))


def shortest(value: float) -> Decimal:
    """The shortest decimal, of 1 to 9 significant digits, that reads back as
    the same float32 as `value`, written without an exponent."""
    held = struct.unpack("<f", struct.pack("<f", value))[0]
    for digits in range(1, 10):
        said = f"{held:.{digits}g}"
        if struct.unpack("<f", struct.pack("<f", float(said)))[0] == held:
            return Decimal(format(Decimal(said), "f"))
    return Decimal(format(Decimal(f"{held:.9g}"), "f"))


def month_of(value: float) -> date:
    """A Stata `%tm` value, months since January 1960, as its month's first day."""
    months = round(value)
    return date(1960 + months // 12, months % 12 + 1, 1)


def levels(table: Table) -> dict[date, Decimal]:
    """The index's level for each month it states, by the month's first day;
    Refused where the file holds no `GPR` or `month` column."""
    if not any(v.name == INDEX for v in table.variables):
        raise Refused(f"the file holds no {INDEX} column")
    months = table.column(MONTH)
    values = table.column(INDEX)
    return {
        month_of(month): shortest(value)
        for month, value in zip(months, values, strict=True)
        if month is not None and value is not None
    }


def write(
    variables: Sequence[Variable],
    rows: Sequence[Sequence[float | None]],
    *,
    release: int = 118,
    byteorder: str = "LSF",
    label: str = "",
    timestamp: str = "",
) -> bytes:
    """A release 118 or 119 file of float32 columns, None written as Stata's
    missing value: for the sample data and the tests."""
    if release not in RELEASES:
        raise ValueError(f"only releases {RELEASES} are written")
    order = "<" if byteorder == "LSF" else ">"
    count = "I" if release == 119 else "H"
    k, n = len(variables), len(rows)

    def fixed(text: str, width: int) -> bytes:
        return text.encode("utf-8")[: width - 1].ljust(width, b"\0")

    said = label.encode("utf-8")
    stamp = timestamp.encode("ascii")
    header = (
        b"<stata_dta><header><release>%d</release><byteorder>%s</byteorder>"
        % (release, byteorder.encode())
        + b"<K>" + struct.pack(order + count, k) + b"</K>"
        + b"<N>" + struct.pack(order + "Q", n) + b"</N>"
        + b"<label>" + struct.pack(order + "H", len(said)) + said + b"</label>"
        + b"<timestamp>" + bytes([len(stamp)]) + stamp + b"</timestamp></header>"
    )  # fmt: skip
    missing = struct.pack(order + "I", 0x7F000000)
    data = b"".join(
        missing if value is None else struct.pack(order + "f", value)
        for row in rows
        for value in row
    )
    sections = [
        (b"<variable_types>", struct.pack(order + f"{k}H", *(_FLOAT for _ in variables))),
        (b"<varnames>", b"".join(fixed(v.name, _NAME) for v in variables)),
        (b"<sortlist>", struct.pack(order + f"{k + 1}{count}", *([0] * (k + 1)))),
        (b"<formats>", b"".join(fixed(v.format, _FORMAT) for v in variables)),
        (b"<value_label_names>", b"\0" * (_NAME * k)),
        (b"<variable_labels>", b"".join(fixed(v.label, _LABEL) for v in variables)),
        (b"<characteristics>", b""),
        (b"<data>", data),
        (b"<strls>", b""),
        (b"<value_labels>", b""),
    ]
    map_at = len(header)
    at = map_at + len(b"<map>") + 14 * 8 + len(b"</map>")
    places = [0, map_at]
    body = b""
    for tag, content in sections:
        places.append(at + len(body))
        body += tag + content + tag.replace(b"<", b"</", 1)
    places.append(at + len(body))
    tail = b"</stata_dta>"
    places.append(at + len(body) + len(tail))
    mapped = b"<map>" + struct.pack(order + "14Q", *places) + b"</map>"
    return header + mapped + body + tail
