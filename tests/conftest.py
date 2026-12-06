"""Shared stand-ins: the fictitious files committed with the plugin, a fixed
clock, the deployment's record for the index, and the lake as the sidecar
answers it."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from meridian.operations import as_decimal
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.receive import Heard
from meridian.roles.data.testing import Lake
from meridian.suites import Recorder

from gpr.api import Fetched, SyntheticApi
from gpr.feed import Feed
from gpr.raw import RawStore

#: 15:00 UTC on Sunday 6 December 2026, 10:00 in New York: both files out.
AT = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)
INSTANCE = "gpr"
GPR_MONTHLY = f"{INSTANCE}:gpr_monthly"
DERIVED = "meridian.v1.DerivedSeries"
#: The deployment's record for the index.
INDEX = "INS-GPR"
#: The files' Last-Modified, as index.json serves them.
FIRST_PUBLISHED = datetime(2026, 12, 1, 14, 0, tzinfo=UTC)
REVISED_PUBLISHED = datetime(2026, 12, 4, 23, 43, 42, tzinfo=UTC)


def ns(moment: datetime) -> int:
    return int(moment.timestamp()) * 10**9


def lake(held: bool = True) -> Lake:
    """The lake as a test stands it in, holding the index's record unless
    `held` is False -- then minting none until one is held -- and answering
    a batch of publishers' figures as it answers any row: a row key new
    recorded, the same value again unchanged, a changed one restated."""
    recorder = Lake(INSTANCE)
    if held:
        recorder.instruments.hold(INDEX, ops.Identifier(scheme="symbol", value="GPR", source="gpr"))
    versions: dict[str, tuple[Decimal, str]] = {}

    def derived(params: ops.RecordDerivedSeriesParams) -> ops.RecordDerivedSeriesResult:
        done = ops.RecordDerivedSeriesResult()
        for value in params.values:
            stated = (as_decimal(value.value.value), value.meta.raw.key)
            was = versions.get(value.meta.row_key)
            if was is None:
                done.recorded += 1
            elif was == stated:
                done.unchanged += 1
            else:
                done.restated += 1
            versions[value.meta.row_key] = stated
        return done

    def unminted(params: ops.ResolveIdentifierParams) -> ops.ResolveIdentifierResult:
        """A deployment that mints no record: none found until one is held."""
        if recorder.instruments.records:
            found: ops.ResolveIdentifierResult = recorder.instruments.resolve(params)
            return found
        return ops.ResolveIdentifierResult(found=False, miss_reason=ops.MISS_REASON_NOT_FOUND)

    recorder.answer("RecordDerivedSeries", derived)
    if not held:
        recorder.answer("ResolveIdentifier", unminted)
    return recorder


def sent(recorder: Recorder) -> list[ops.DerivedSeries]:
    """Every level sent, in the order sent."""
    return [v for params in recorder.on("RecordDerivedSeries") for v in params.values]


class Clock:
    """A clock the test moves on."""

    def __init__(self, at: datetime = AT) -> None:
        self.at = at

    def __call__(self) -> datetime:
        return self.at

    def later(self, **delta: float) -> None:
        self.at += timedelta(**delta)


class Older(SyntheticApi):
    """The file as a release 117 file would come: the same bytes, tagged 117."""

    async def get(self, url: str, etag: str = "", last_modified: str = "") -> Fetched:
        got = await super().get(url, etag, last_modified)
        body = got.body.replace(b"<release>118</release>", b"<release>117</release>", 1)
        return Fetched(got.url, got.status, body, got.fetched_at, got.headers)


def feed(
    tmp: Path,
    recorder: Recorder | None = None,
    *,
    api: Any = None,
    now: Callable[[], datetime] | None = None,
) -> Feed:
    """The plugin's work on the lake and the committed files, at `now`: its
    data role class bound to the lake."""
    held = recorder if recorder is not None else lake()
    clock = now or Clock()
    return held.bind(Feed(api or SyntheticApi(clock), RawStore(tmp), now=clock))


def want(
    want_id: str,
    subjects: list[str],
    *,
    day: str = "",
    standing: bool = False,
    dataset: str = GPR_MONTHLY,
    data_type: str = DERIVED,
    valid_from_ns: int = 0,
    valid_until_ns: int = 0,
) -> Heard:  # type: ignore[type-arg]
    return Heard(
        row="ObservationsWanted",
        message=ops.ObservationsWantedEvent(
            want_id=want_id,
            dataset=dataset,
            data_type=data_type,
            subjects=[ops.SubjectRef(entity_id=s) for s in subjects],
            business_date=day,
            standing=standing,
            valid_from_ns=valid_from_ns,
            valid_until_ns=valid_until_ns,
        ),
    )
