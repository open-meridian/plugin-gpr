"""The data suite (meridian.suites), each case the index presents mapped to
the plugin's own conversion of the files committed with it: the index's
level recorded as its publishers' figure (`records-a-derived-series`), and
the role's cases every data plugin presents -- a record that does not
resolve reported missing, a subject declined, a standing want withdrawn,
its dataset's licence read, and its feed delay.

The index is neither a price, a trade, a quote nor an outcome, and its
level is its publishers' figure, never a rate: every case about one is the
SDK's list for a plugin that records none (`RATES_NOT_PRESENTED`, but the
derived series this plugin presents) or the rates cases, each with why.

The cases every suite holds that the SDK answers (a replacement, the
template catalogue, an event group heard) are the SDK's.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path

from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles.data.testing import (
    RATES_CASES,
    RATES_NOT_PRESENTED,
    Instruments,
    feed_delay,
)
from meridian.suites import ANSWERED_BY_SDK, Recorder, run

from conftest import GPR_MONTHLY, INDEX, feed, want

PRESENTED = (
    "records-a-derived-series",
    "an-asset-that-does-not-resolve",
    "a-subject-declined",
    "a-standing-want-withdrawn",
    "reads-its-datasets-licences",
    "reports-its-feed-delay",
)
NOT_PRESENTED = {
    **{c: why for c, why in RATES_NOT_PRESENTED.items() if c not in PRESENTED},
    **{c: "its index's level is its publishers' figure, never a rate" for c in RATES_CASES},
    "records-a-datasets-liveness": "it reads one file a day and streams nothing",
    "reads-a-calendar": "its dataset declares no calendar: the index is monthly",
    "asks-for-a-settlement-date": "an index level settles nothing",
}


IDENTIFIER = ops.Identifier(scheme="symbol", value="GPR", source="gpr")


def _held(recorder: Recorder, *records: str) -> None:
    """The deployment holding the index's record -- or `records`, each under
    its identifier -- resolved as the platform resolves them."""
    store = Instruments().answering(recorder)
    for record in records or (INDEX,):
        store.hold(record, IDENTIFIER)


def producers(tmp: Path) -> dict[str, Callable[[Recorder], Awaitable[None]]]:
    async def levels(recorder: Recorder) -> None:
        # The file read: each month's level its publishers' figure.
        _held(recorder)
        await feed(tmp / "levels", recorder).check()
        sent = [v for p in recorder.on("RecordDerivedSeries") for v in p.values]
        assert len(sent) == 36 and all(v.published_by for v in sent)

    async def two_records(recorder: Recorder) -> None:
        # Two of the deployment's records hold the index's identifier.
        _held(recorder, "INS-GPR-A", "INS-GPR-B")
        await feed(tmp / "two", recorder).check()

    async def delayed(recorder: Recorder, latency: object) -> None:
        # Each level recorded unasked has its age at the edge recorded, by the
        # file's Last-Modified, then reported.
        _held(recorder)
        work = feed(tmp / "delayed", recorder)
        work.wants.latency = latency
        await work.check()

    async def declined(recorder: Recorder) -> None:
        _held(recorder)
        work = feed(tmp / "declined", recorder)
        asked = want("w-2", ["INS-NOT-THE-INDEX"], day="2026-11-01").message
        recorder.answer("ObservationsWanted", lambda _: asked)
        await recorder.hear(work, "ObservationsWanted")

    async def withdrawn(recorder: Recorder) -> None:
        _held(recorder)
        work = feed(tmp / "withdrawn", recorder)
        recorder.answer(
            "WantWithdrawn",
            lambda _: ops.WantWithdrawnEvent(want_id="w-standing", dataset=GPR_MONTHLY),
        )
        await recorder.hear(work, "WantWithdrawn")

    async def licences(recorder: Recorder) -> None:
        recorder.answer(
            "ListDatasets",
            lambda _: ops.ListDatasetsResult(licences=[ops.DatasetLicence(dataset=GPR_MONTHLY)]),
        )
        work = feed(tmp / "licences", recorder)
        await work.wants.read_licences()
        assert work.wants.licensed == {GPR_MONTHLY}

    return {
        "records-a-derived-series": levels,
        "an-asset-that-does-not-resolve": two_records,
        "reports-its-feed-delay": feed_delay(delayed),
        "a-subject-declined": declined,
        "a-standing-want-withdrawn": withdrawn,
        "reads-its-datasets-licences": licences,
    }


def test_the_data_suite_passes(tmp_path: Path) -> None:
    report = run("data", producers(tmp_path), not_presented=NOT_PRESENTED, instance_id="gpr")
    assert report.passed, report.failures
    assert sorted(report.not_presented) == sorted(NOT_PRESENTED)
    assert sorted(report.passed_cases) == sorted([*PRESENTED, *ANSWERED_BY_SDK])
    assert report.answered_by_sdk == list(ANSWERED_BY_SDK)
