"""The global Geopolitical Risk Index into the lake: each month's level
recorded as its publishers' figure when the file changes, and any month
recorded when the lake wants it.

**The file.** Once a day the publishers' file is read (api.py): the whole
index, every month, in Stata's format (dta.py). Once a file has been
recorded, the next read asks with its ETag and `Last-Modified`, and an
unchanged file answers 304 and records nothing. A file of another release,
or without its `GPR` column, is said on Connection, and nothing is recorded
from it.

**A level.** Each month the file states is one `DerivedSeries` row named
`level`, its value an index level based 1985:2019=100, marked
`published_by` its publishers, its rule their index's definition
(`caldara_iacoviello_gpr`, version 1), no inputs, against the index's
record; recorded with `RecordDerivedSeries`. Its row key is the record and
the month (`<INS->:<YYYY-MM>`); it is valid from the month's first day,
midnight in New York, to the next month's, its business date that first
day, its published time the file's `Last-Modified`, its raw record the
file's copy in storage.

**Revisions.** The latest months are preliminary and revised, sometimes
further back. Each month's level as last recorded is noted in storage
(raw.py), so a file read again records only the months whose value changed,
each the same row key's next version, and a restart records nothing new.

**The subject.** The index's record is a referential `INS-` record of type
`index`, named `symbol: GPR@gpr`, resolved through the SDK's
`rates.Feed.subject` once per process. Until the deployment holds it the
levels wait: the miss is reported once a day (`report_missing_instrument`),
asked again within the day, and nothing is recorded. The plugin mints
nothing.

**Wants.** The lake asks `gpr_monthly` for the index's record: a business
date (its month), a range of time, or the latest month. They are answered
from the file; any other subject is declined `not_covered`, a range ending
before January 1985 `beyond_history`, a month the file does not state
`source_silent`.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import meridian
from meridian.operations import (
    DerivedSeries,
    MeasureRef,
    ObservationMeta,
    SourceTime,
    SubjectRef,
)
from meridian.plugin.v1 import operations_pb2 as ops
from meridian.roles import Latency, data
from meridian.roles.data import rates

from . import api as site
from . import dta
from .declared import DAY_TIME_ZONE, DERIVED, GPR_MONTHLY, KEYS
from .raw import Noted, RawStore

log = logging.getLogger("gpr")

NEW_YORK = ZoneInfo(DAY_TIME_ZONE)
#: The source this plugin names on what it reports missing, and the index's identifier.
SOURCE = "gpr"
IDENTIFIER = ("symbol", "GPR", SOURCE)
DESCRIPTION = "Caldara-Iacoviello Geopolitical Risk Index (GPR)"
INSTRUMENT_TYPE = "index"
#: The row's series, rule and publishers.
SERIES = "level"
DEFINITION = "caldara_iacoviello_gpr"
DEFINITION_VERSION = 1
PUBLISHED_BY = "Dario Caldara and Matteo Iacoviello"
INDEX_BASE = "1985:2019=100"
#: The index's first month.
FIRST_MONTH = date(1985, 1, 1)
#: The lake's batch of derived values.
BATCH = 500
#: How many published-to-recorded times are kept for the Lag column.
LAGS = 2000
#: How often the file is read: once a day.
READ_EVERY = timedelta(days=1)


def _ns(moment: datetime) -> int:
    return int(moment.timestamp() * 1_000_000) * 1000


def month_start(month: date) -> datetime:
    return datetime(month.year, month.month, 1, tzinfo=NEW_YORK)


def next_month(month: date) -> date:
    return date(month.year + month.month // 12, month.month % 12 + 1, 1)


@dataclass(frozen=True)
class Outcome:
    recorded: int = 0
    restated: int = 0
    unchanged: int = 0


@dataclass(frozen=True)
class Read:
    """A file as read: each month's level, its key in storage, its
    `Last-Modified` in nanoseconds and as stated, and its ETag."""

    levels: dict[date, Decimal]
    raw: str
    published_ns: int
    last_modified: str
    etag: str


@dataclass
class Status:
    """What the plugin last did, for its pages; held in memory, lost on a
    restart and read again by the first check."""

    mode: str = "live"
    started_at: datetime | None = None
    checked_at: datetime | None = None
    #: When the site last answered, with a file or a 304.
    read_at: datetime | None = None
    #: When a file was last downloaded (a 200), for the citation.
    downloaded_at: datetime | None = None
    error: str = ""
    #: Why the last file was not read: its release, or no GPR column.
    refused: str = ""
    fetches: int = 0
    not_modified: int = 0
    release: int = 0
    last_modified: str = ""
    etag: str = ""
    months: int = 0
    first_month: date | None = None
    last_month: date | None = None
    #: The deployment's record for the index, or why there is none.
    instrument_id: str = ""
    miss: str = ""
    #: Months recorded for the first time, and revisions recorded.
    recorded: int = 0
    revised: int = 0
    #: Seconds from the file's Last-Modified to recording, for files read while it ran.
    lags: list[int] = field(default_factory=list)


class Failed(Exception):  # noqa: N818 - what an answer was
    """The site refused or did not answer; its words."""


class Feed(data.Role):
    """The plugin's data role class, its acts made on itself -- registered
    with `meridian.run`, or bound to the suite's `Recorder` in its tests --
    reading the file, resolving the index, recording levels, answering wants."""

    def __init__(
        self,
        api: site.Api,
        raw: RawStore,
        now: Callable[[], datetime] = site.utc_now,
    ) -> None:
        self.api = api
        self.raw = raw
        self.now = now
        clock = lambda: _ns(self.now())  # noqa: E731 - one clock for all
        self.wants = data.Wants(self, KEYS, clock_ns=clock)
        # Each level recorded unasked has its age at the edge recorded, by
        # the file's Last-Modified, and reported (`__main__`).
        self.latency = Latency(self, clock_ns=clock)
        self.wants.latency = self.latency
        self.rates = rates.Feed(
            self, SOURCE, wants=self.wants, day_zone=DAY_TIME_ZONE, clock_ns=clock
        )
        self.status = Status(mode=api.mode, started_at=now())
        #: The last file read and not yet wholly recorded, while its levels wait.
        self.pending: Read | None = None
        #: The last file read, for wants.
        self.last: Read | None = None
        #: The ETag and Last-Modified asked with: a file wholly recorded.
        self.validators: tuple[str, str] = ("", "")
        #: When the site last answered: the next read is a day later.
        self.answered_at: datetime | None = None

    def use(self, api: site.Api) -> None:
        """Read from `api` from now on: the settings changed. The next read
        asks unconditionally."""
        if api.mode != self.api.mode:
            self.validators = ("", "")
            self.last = self.pending = None
        self.answered_at = None
        self.api = api
        self.status.mode = api.mode

    # ── Reading the file ────────────────────────────────────────────────

    async def fetch(self) -> Read | None:
        """The file, read; None where it is unchanged since it was recorded.
        Failed where the site refused or did not answer, or the file is not
        read (its reason on `status.refused`)."""
        etag, modified = self.validators
        try:
            fetched = await self.api.get(site.FILE, etag, modified)
        except site.Unreachable as failed:
            raise Failed(str(failed)) from failed
        self.status.fetches += 1
        if fetched.status in (200, 304):
            self.answered_at = self.now()
        if fetched.status == 304:
            self.status.not_modified += 1
            self.status.read_at = self.now()
            return None
        if fetched.status != 200:
            raise Failed(fetched.error)
        key = self.raw.keep(fetched)
        self.status.read_at = self.status.downloaded_at = self.now()
        self.status.last_modified, self.status.etag = fetched.last_modified, fetched.etag
        try:
            table = dta.read(fetched.body)
            self.status.release = table.release
            levels = dta.levels(table)
        except dta.Refused as refused:
            self.status.refused = str(refused)
            log.warning("the file was not read: %s", refused)
            raise Failed(f"the file was not read: {refused}") from refused
        self.status.refused = ""
        self.status.months = len(levels)
        self.status.first_month = min(levels, default=None)
        self.status.last_month = max(levels, default=None)
        read = Read(levels, key, fetched.last_modified_ns, fetched.last_modified, fetched.etag)
        self.last = read
        return read

    # ── Resolving ───────────────────────────────────────────────────────

    async def subject(self) -> str:
        """The deployment's record for the index, resolved once per process by
        the SDK; empty, reported missing once a day, where none is held."""
        if self.status.instrument_id:
            return self.status.instrument_id
        found = await self.rates.subject(
            IDENTIFIER, description=DESCRIPTION, instrument_type=INSTRUMENT_TYPE
        )
        self.status.instrument_id = found
        self.status.miss = "" if found else "waiting for its record"
        return found

    # ── Converting and recording ────────────────────────────────────────

    @staticmethod
    def row_key(instrument_id: str, month: date) -> str:
        """A level's row key: the index's record and the month, never its
        published time -- a revision is its next version."""
        return f"{instrument_id}:{month:%Y-%m}"

    def level(
        self, instrument_id: str, month: date, value: Decimal, published_ns: int, raw: str
    ) -> DerivedSeries:
        """The index's level for `month` as its publishers' figure."""
        start = month_start(month)
        return DerivedSeries(
            meta=ObservationMeta(
                row_key=self.row_key(instrument_id, month),
                subjects=[SubjectRef(entity_id=instrument_id)],
                source=ops.Source(dataset=self.wants.dataset(GPR_MONTHLY)),
                valid_from_ns=_ns(start),
                valid_until_ns=_ns(month_start(next_month(month))),
                business_date=month.isoformat(),
                source_times=(
                    [SourceTime(kind="published", at_ns=published_ns)] if published_ns else []
                ),
                raw=self.plugin.raw_record(raw[:256]) if raw else None,
            ),
            series=SERIES,
            value=rates.index_level(value, INDEX_BASE),
            rule=MeasureRef(definition=DEFINITION, version=DEFINITION_VERSION),
            published_by=PUBLISHED_BY,
        )

    def rows(
        self, instrument_id: str, read: Read, months: Iterable[date], changed_only: bool
    ) -> list[DerivedSeries]:
        """The levels of `months` the file states. With `changed_only`, only
        those whose value differs from what was last recorded; otherwise a
        month recorded before names the file and time it was recorded from,
        so the lake answers it unchanged."""
        held: list[DerivedSeries] = []
        for month in sorted(set(months)):
            value = read.levels.get(month)
            if value is None:
                continue
            key = self.row_key(instrument_id, month)
            noted = self.raw.noted(key)
            if noted is not None and noted.value == str(value):
                if changed_only:
                    continue
                held.append(self.level(instrument_id, month, value, noted.published_ns, noted.raw))
                continue
            if noted is not None:
                self.status.revised += 1
            else:
                self.status.recorded += 1
            self.raw.note(key, Noted(str(value), read.raw, read.published_ns))
            held.append(self.level(instrument_id, month, value, read.published_ns, read.raw))
        return held

    async def record(self, rows: Sequence[DerivedSeries], unasked: bool = True) -> Outcome:
        """Send levels in the lake's batches, each answer counted to
        `gpr_monthly`; levels recorded unasked have their age at the edge
        recorded. A derived value answers no want by its ID: the lake holds
        it under the dataset, where the reader that wanted it reads it."""
        counts = self.wants.counts
        before = (counts.recorded, counts.restated, counts.unchanged)
        dataset = self.wants.dataset(GPR_MONTHLY)
        for start in range(0, len(rows), BATCH):
            batch = list(rows[start : start + BATCH])
            done = await self.record_derived_series(values=batch)
            self.wants.count(done, GPR_MONTHLY)
            latency = self.wants.latency
            if unasked and latency is not None:
                for row in batch:
                    age = latency.aged(dataset, "AGE_HOP_EDGE", row, self.wants.session)
                    if age >= 0:
                        self.status.lags[:] = [*self.status.lags[-(LAGS - 1) :], age // 10**9]
        self.raw.save_levels()
        return Outcome(
            counts.recorded - before[0], counts.restated - before[1], counts.unchanged - before[2]
        )

    def due(self) -> bool:
        """Whether the file is read again: a day after the site last answered."""
        return self.answered_at is None or self.now() >= self.answered_at + READ_EVERY

    async def check(self) -> Outcome:
        """Read the file once a day unless a read one still waits, and record
        each month whose level changed, once the index's record is held."""
        self.status.checked_at = self.now()
        if self.pending is None:
            if not self.due():
                return Outcome()
            try:
                self.pending = await self.fetch()
            except Failed as failed:
                self.status.error = str(failed)
                return Outcome()
        self.status.error = ""
        read = self.pending
        if read is None:
            return Outcome()
        instrument_id = await self.subject()
        if not instrument_id:
            return Outcome()
        rows = self.rows(instrument_id, read, read.levels, changed_only=True)
        try:
            done = await self.record(rows)
        except meridian.MeridianError as refused:
            self.status.error = f"the deployment refused a recording: {refused}"
            return Outcome()
        self.pending = None
        self.validators = (read.etag, read.last_modified)
        if done.recorded or done.restated:
            log.info("%d levels recorded, %d restated", done.recorded, done.restated)
        return done

    # ── Wants ───────────────────────────────────────────────────────────

    async def on_observations_wanted(
        self, heard: meridian.Heard[ops.ObservationsWantedEvent]
    ) -> None:
        """Record what the lake wants of `gpr_monthly`, or decline it (the
        SDK's `Wants.hear`, answered by `answer`)."""
        await self.wants.hear(heard, self.answer)

    async def on_want_withdrawn(self, heard: meridian.Heard[ops.WantWithdrawnEvent]) -> None:
        """A standing want withdrawn: the index is pushed all the same."""
        self.wants.withdraw(heard.message.want_id)
        log.info("standing want %s withdrawn", heard.message.want_id)

    def _months(self, want: ops.ObservationsWantedEvent, read: Read) -> list[date]:
        """The months a want asks for; the latest the file states for none."""
        if want.business_date:
            day = date.fromisoformat(want.business_date)
            return [date(day.year, day.month, 1)]
        if want.valid_from_ns or want.valid_until_ns:
            start = datetime.fromtimestamp(want.valid_from_ns // 10**9, NEW_YORK).date()
            until = want.valid_until_ns - 1 if want.valid_until_ns else _ns(self.now())
            end = datetime.fromtimestamp(until // 10**9, NEW_YORK).date()
            month, held = date(start.year, start.month, 1), []
            while month <= end:
                held.append(month)
                month = next_month(month)
            return held
        return [max(read.levels)] if read.levels else []

    async def answer(
        self,
        want: ops.ObservationsWantedEvent,
        key: str,
        subjects: list[str],
        kinds: tuple[int, ...],
    ) -> dict[str, str]:
        """One want answered from the file: the levels asked for recorded,
        and each subject declined, with why."""
        if key not in KEYS or want.data_type not in ("", DERIVED):
            return {s: "not_covered" for s in subjects}
        instrument_id = await self.subject()
        declined = {s: "not_covered" for s in subjects if s != instrument_id}
        if instrument_id not in subjects:
            return declined
        read = self.last
        if read is None:
            try:
                read = await self._read_unconditionally()
            except Failed as failed:
                log.warning("want %s: the file was not read: %s", want.want_id, failed)
                return {**declined, instrument_id: "source_silent"}
        months = self._months(want, read)
        if months and max(months) < FIRST_MONTH:
            return {**declined, instrument_id: "beyond_history"}
        rows = self.rows(instrument_id, read, months, changed_only=False)
        if not rows:
            return {**declined, instrument_id: "source_silent"}
        await self.record(rows, unasked=False)
        if want.standing:
            self.wants.stand(want, [instrument_id], kinds)
        return declined

    async def _read_unconditionally(self) -> Read:
        held, self.validators = self.validators, ("", "")
        try:
            read = await self.fetch()
        finally:
            self.validators = held
        assert read is not None  # asked unconditionally, never a 304
        return read


def downloaded_on(status: Status) -> str:
    """The day the file was last downloaded, UTC, as the citation names it."""
    at = status.downloaded_at
    return at.astimezone(UTC).date().isoformat() if at else ""
