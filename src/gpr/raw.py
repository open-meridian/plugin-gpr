"""Each file read, kept as received, in the plugin's own storage.

A data plugin keeps its source's raw records in the storage the deployment
grants an edge plugin (`meridian.edge.storage_dir()`), and every row it
records names the one it was converted from (`ObservationMeta.raw`). Here
that is each file the site answered with, gzipped, kept before anything is
read from it, and named by its ETag: a file read again under the same ETag
is the copy already kept, never a second one.

One kind of raw record, `responses` (declared.py), in units of a month of
receipt: `responses/<YYYY-MM>/<received>-<etag>.dta.gz`, its key that path.
A month's unit is written to only in that month, so once its last record is
past the kind's window it is moved whole, as the SDK's
`responses_past_window` setting says: archived (`plugin.archive_unit`),
deleted (`plugin.delete_unit`, which a deployment's hold refuses, keeping
it) or kept.

**What each month was last recorded as.** The file holds every month, and a
revision changes only some. So each month's level as last recorded -- its
value, the file it was read from and that file's `Last-Modified` -- is noted
under `levels.json` at the storage's root: a file read again records only
the months whose value changed, each the same row key's next version, and a
restart records nothing new.

Where no storage is granted -- a test, a preview -- the store keeps its
records in a directory of its own and moves nothing.
"""

from __future__ import annotations

import gzip
import json
import logging
import re
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any

import meridian
from meridian import edge

from .api import Fetched

log = logging.getLogger("gpr")

#: The kind of raw record, and its default window: ten years.
RESPONSES = "responses"
DEFAULT_WINDOW_DAYS = 3650
#: The longest a window may be set to, which the storage declaration states.
MOST_WINDOW_DAYS = 36500
#: Where each month's level as last recorded is noted, at the storage's root.
LEVELS = "levels.json"


def _ns(moment: datetime) -> int:
    return int(moment.timestamp() * 1_000_000) * 1000


def name_of(fetched: Fetched) -> str:
    """A file's name in storage: its ETag, or where it states none the start
    of its content's digest."""
    tag = re.sub(r"[^A-Za-z0-9-]", "-", fetched.etag.removeprefix("W/").strip('"'))[:60]
    return tag.strip("-") or sha256(fetched.body).hexdigest()[:16]


@dataclass(frozen=True)
class Unit:
    """A month of files: its path in storage, and what it holds."""

    unit: str
    records: int
    first_ns: int
    last_ns: int


@dataclass(frozen=True)
class Noted:
    """A month's level as last recorded: its value as written, the file's key
    and that file's `Last-Modified`, in nanoseconds."""

    value: str
    raw: str
    published_ns: int


class RawStore:
    """Files kept under `root`: the granted storage, or a directory of the
    store's own where none is granted (`granted` False)."""

    def __init__(self, root: Path | None = None) -> None:
        self._given = root
        self._root: Path | None = None
        self._granted = False
        self._levels: dict[str, Noted] | None = None

    def open(self) -> Path:
        """Where the files are kept, read once: from the class's `on_start`,
        once the plugin has registered, since on an instance run as shards or
        with a standby pod its storage is the shard's own folder."""
        if self._root is None:
            granted = self._given if self._given is not None else edge.storage_dir()
            self._granted = granted is not None
            self._root = (
                Path(granted) if granted is not None else Path(tempfile.mkdtemp(prefix="gpr-"))
            )
            self._levels = None
        return self._root

    def close(self) -> None:
        """Forget where the files are kept, as the plugin stops."""
        self._root = None

    @property
    def root(self) -> Path:
        return self.open()

    @property
    def granted(self) -> bool:
        self.open()
        return self._granted

    def keep(self, fetched: Fetched) -> str:
        """Keep a file before anything is read from it, once per ETag; its key."""
        name = name_of(fetched)
        held = sorted((self.root / RESPONSES).glob(f"*/*-{name}.dta.gz"))
        if held:
            return str(held[0].relative_to(self.root))
        at = fetched.fetched_at.astimezone(UTC)
        key = f"{RESPONSES}/{at:%Y-%m}/{at:%Y%m%dT%H%M%S%fZ}-{name}.dta.gz"
        target = self.root / key
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".partial")
        partial.write_bytes(gzip.compress(fetched.body, mtime=0))
        partial.replace(target)
        return key

    def read(self, key: str) -> bytes | None:
        """A kept file by its key, or None where storage no longer holds it."""
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root.resolve()) or not path.is_file():
            return None
        return gzip.decompress(path.read_bytes())

    def keys(self) -> list[str]:
        """Every kept file's key, oldest first."""
        held = self.root / RESPONSES
        if not held.is_dir():
            return []
        return sorted(str(p.relative_to(self.root)) for p in held.glob("*/*.dta.gz"))

    # ── What each month was last recorded as ────────────────────────────

    def levels(self) -> dict[str, Noted]:
        """Each month's level as last recorded, by row key."""
        if self._levels is None:
            try:
                read: Any = json.loads((self.root / LEVELS).read_text())
            except (OSError, ValueError):
                read = {}
            self._levels = {
                key: Noted(str(held[0]), str(held[1]), int(held[2]))
                for key, held in (read.items() if isinstance(read, dict) else ())
                if isinstance(held, list) and len(held) == 3
            }
        return self._levels

    def noted(self, row_key: str) -> Noted | None:
        return self.levels().get(row_key)

    def note(self, row_key: str, noted: Noted) -> None:
        self.levels()[row_key] = noted

    def save_levels(self) -> None:
        """Write what each month was last recorded as."""
        held = {k: [n.value, n.raw, n.published_ns] for k, n in sorted(self.levels().items())}
        target = self.root / LEVELS
        partial = target.with_suffix(".partial")
        partial.write_text(json.dumps(held, indent=0))
        partial.replace(target)

    # ── Moving past the window ──────────────────────────────────────────

    def units(self) -> Iterator[Unit]:
        """Each month of files in storage, oldest first."""
        held = self.root / RESPONSES
        if not held.is_dir():
            return
        for month in sorted(p for p in held.iterdir() if p.is_dir()):
            read = (_received(p.name) for p in month.glob("*.dta.gz"))
            stamps = sorted(s for s in read if s is not None)
            if stamps:
                yield Unit(
                    str(month.relative_to(self.root)), len(stamps), _ns(stamps[0]), _ns(stamps[-1])
                )

    async def tend(
        self, plugin: meridian.Plugin, window_days: int, past_window: str, now: datetime
    ) -> dict[str, int]:
        """Move each month past the window as `past_window` says, and say on
        the heartbeat what storage holds; what it came to."""
        done = {"archived": 0, "deleted": 0, "kept": 0, "refused": 0}
        if not self.granted:
            return done
        cut = _ns(now - timedelta(days=window_days))
        this_month = f"{RESPONSES}/{now.astimezone(UTC):%Y-%m}"
        for unit in list(self.units()):
            if unit.last_ns >= cut or unit.unit == this_month:
                continue
            if past_window not in ("archived", "deleted"):
                done["kept"] += 1
                continue
            move = plugin.archive_unit if past_window == "archived" else plugin.delete_unit
            try:
                await move(
                    RESPONSES,
                    unit.unit,
                    record_count=unit.records,
                    first_received_ns=unit.first_ns,
                    last_received_ns=unit.last_ns,
                )
                done[past_window] += 1
            except meridian.MeridianError as refused:
                log.warning("%s: %s refused, kept: %s", unit.unit, past_window, refused)
                done["refused"] += 1
        plugin.stored = [self.span()]
        return done

    def span(self) -> Any:
        """What storage holds of the kind, for the heartbeat."""
        from meridian.v1 import sidecar_pb2

        units = list(self.units())
        return sidecar_pb2.StoredSpan(
            record_kind=RESPONSES,
            record_count=sum(u.records for u in units),
            first_received_ns=units[0].first_ns if units else 0,
            last_received_ns=units[-1].last_ns if units else 0,
        )


def _received(name: str) -> datetime | None:
    try:
        return datetime.strptime(name.split("-", 1)[0], "%Y%m%dT%H%M%S%fZ").replace(tzinfo=UTC)
    except ValueError:
        return None
