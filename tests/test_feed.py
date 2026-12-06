"""The index into the lake: each month's level its publishers' figure, a
revision only the months it changed, an unchanged file nothing, a missing
record waited for, a file not read said, and wants answered or declined."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops

from gpr.api import FILE, SyntheticApi
from gpr.feed import NEW_YORK, Feed, Outcome
from gpr.raw import RawStore

from conftest import (
    FIRST_PUBLISHED,
    GPR_MONTHLY,
    INDEX,
    REVISED_PUBLISHED,
    Clock,
    Older,
    feed,
    lake,
    ns,
    sent,
    want,
)


async def test_the_first_read_records_each_month_as_the_publishers_figure(
    tmp_path: Path,
) -> None:
    recorder = lake()
    work = feed(tmp_path, recorder)
    done = await work.check()
    rows = sent(recorder)
    assert done.recorded == 36 and len(rows) == 36
    assert [r.meta.row_key for r in rows[:2]] == [f"{INDEX}:2024-01", f"{INDEX}:2024-02"]
    assert rows[-1].meta.row_key == f"{INDEX}:2026-12"
    first = rows[0]
    assert first.series == "level" and first.published_by == "Dario Caldara and Matteo Iacoviello"
    assert first.rule.definition == "caldara_iacoviello_gpr" and first.rule.version == 1
    assert ops.ValueUnit.Name(first.value.unit) == "VALUE_UNIT_INDEX"
    assert first.value.index_base == "1985:2019=100"
    assert not first.inputs
    assert [s.entity_id for s in first.meta.subjects] == [INDEX]
    assert first.meta.source.dataset == GPR_MONTHLY
    # The month, from its first day's midnight in New York to the next month's.
    assert first.meta.business_date == "2024-01-01"
    assert first.meta.valid_from_ns == ns(datetime(2024, 1, 1, tzinfo=NEW_YORK))
    assert first.meta.valid_until_ns == ns(datetime(2024, 2, 1, tzinfo=NEW_YORK))
    # Published when the file was last modified; its raw record the file's copy.
    assert [(t.kind, t.at_ns) for t in first.meta.source_times] == [
        (ops.SOURCE_TIME_KIND_PUBLISHED, ns(FIRST_PUBLISHED))
    ]
    assert first.meta.raw.key.endswith("-sample-1.dta.gz")
    assert work.raw.read(first.meta.raw.key) == SyntheticApi().answers[0].body
    # The shortest decimal that reads back as the file's float32.
    assert all(len(str(as_decimal(r.value.value)).replace(".", "")) <= 9 for r in rows)
    assert work.status.recorded == 36 and work.status.release == 118


async def test_a_revision_records_only_the_months_it_changed(tmp_path: Path) -> None:
    recorder = lake()
    clock = Clock()
    api = SyntheticApi(clock)
    work = feed(tmp_path, recorder, api=api, now=clock)
    await work.check()
    api.revision = 1
    clock.later(days=1)
    done = await work.check()
    revised = sent(recorder)[36:]
    assert [r.meta.row_key for r in revised] == [f"{INDEX}:2026-11", f"{INDEX}:2026-12"]
    assert done.restated == 2 and done.recorded == 0
    assert all([t.at_ns for t in r.meta.source_times] == [ns(REVISED_PUBLISHED)] for r in revised)
    assert all(r.meta.raw.key.endswith("-sample-2.dta.gz") for r in revised)
    assert work.status.revised == 2
    # The second read asked with the first file's ETag and Last-Modified.
    assert api.asked[-1] == (FILE, '"sample-1"', "Tue, 01 Dec 2026 14:00:00 GMT")


async def test_an_unchanged_file_records_nothing(tmp_path: Path) -> None:
    recorder = lake()
    clock = Clock()
    work = feed(tmp_path, recorder, now=clock)
    await work.check()
    assert await work.check() == Outcome()  # within the day: not read again
    clock.later(days=1)
    await work.check()
    assert len(sent(recorder)) == 36
    assert work.status.not_modified == 1 and work.status.fetches == 2


async def test_a_restart_records_nothing_new(tmp_path: Path) -> None:
    recorder = lake()
    await feed(tmp_path, recorder).check()
    again = recorder.bind(Feed(SyntheticApi(Clock()), RawStore(tmp_path), now=Clock()))
    await again.check()
    assert len(sent(recorder)) == 36


async def test_with_no_record_held_the_miss_is_reported_once_and_nothing_recorded(
    tmp_path: Path,
) -> None:
    recorder = lake(held=False)
    clock = Clock()
    work = feed(tmp_path, recorder, now=clock)
    await work.check()
    clock.later(hours=2)
    await work.check()
    (missed,) = recorder.on("ReportMissingInstrument")
    assert missed.source == "gpr"
    assert [(i.scheme, i.value, i.source) for i in missed.identifiers] == [("symbol", "GPR", "gpr")]
    (asked,) = {
        (p.stated_description, p.stated_asset_class) for p in recorder.on("ResolveIdentifier")
    }
    assert asked == (
        "Caldara-Iacoviello Geopolitical Risk Index (GPR)",
        ops.ASSET_CLASS_REFERENTIAL,
    )
    assert not sent(recorder) and work.status.miss == "waiting for its record"
    assert work.status.fetches == 1  # the file read waits with its levels
    # The record held: the waiting levels recorded.
    recorder.instruments.hold(INDEX, ops.Identifier(scheme="symbol", value="GPR", source="gpr"))
    clock.later(hours=2)
    await work.check()
    assert len(sent(recorder)) == 36 and work.status.miss == ""


async def test_a_file_of_another_release_is_said_and_nothing_recorded(tmp_path: Path) -> None:
    recorder = lake()
    work = feed(tmp_path, recorder, api=Older(Clock()))
    await work.check()
    assert not sent(recorder)
    assert "release 117" in work.status.refused and "release 117" in work.status.error


async def test_a_month_wanted_is_recorded(tmp_path: Path) -> None:
    recorder = lake()
    work = feed(tmp_path, recorder)
    await work.on_observations_wanted(want("w-day", [INDEX], day="2026-11-15"))
    (row,) = sent(recorder)
    assert row.meta.row_key == f"{INDEX}:2026-11" and row.meta.business_date == "2026-11-01"
    assert not recorder.on("DeclineWant")
    start = ns(datetime(2025, 1, 1, tzinfo=NEW_YORK))
    until = ns(datetime(2025, 4, 1, tzinfo=NEW_YORK))
    await work.on_observations_wanted(
        want("w-range", [INDEX], valid_from_ns=start, valid_until_ns=until, standing=True)
    )
    ranged = sent(recorder)[1:]
    assert [r.meta.business_date for r in ranged] == ["2025-01-01", "2025-02-01", "2025-03-01"]
    assert list(work.wants.standing) == ["w-range"]


async def test_what_is_declined_and_why(tmp_path: Path) -> None:
    recorder = lake()
    work = feed(tmp_path, recorder)
    await work.on_observations_wanted(want("w-1", ["INS-OTHER", INDEX], day="2027-03-01"))
    await work.on_observations_wanted(want("w-2", [INDEX], day="1984-06-01"))
    await work.on_observations_wanted(
        want("w-3", [INDEX], data_type="meridian.v1.Price", day="2026-11-01")
    )
    declined = {
        (d.want_id, s.entity_id): d.reason for d in recorder.on("DeclineWant") for s in d.subjects
    }
    assert declined == {
        ("w-1", "INS-OTHER"): ops.UNANSWERED_REASON_NOT_COVERED,
        ("w-1", INDEX): ops.UNANSWERED_REASON_SOURCE_SILENT,
        ("w-2", INDEX): ops.UNANSWERED_REASON_BEYOND_HISTORY,
        ("w-3", INDEX): ops.UNANSWERED_REASON_NOT_COVERED,
    }
    assert not sent(recorder)
