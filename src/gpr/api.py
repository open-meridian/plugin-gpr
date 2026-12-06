"""The publishers' file, and its stand-in.

One request is made, and nothing else: a GET of
`https://www.matteoiacoviello.com/gpr_files/data_gpr_export.dta`, Stata's
format (dta.py), the same data as the `.xls` the publishers' page also
links. No key, no account and no API: the plugin asks once a day, with a
User-Agent naming itself and its repository, and conditionally once it has
recorded a file (`If-None-Match` with the file's ETag, `If-Modified-Since`
with its `Last-Modified`), so an unchanged file answers 304 and nothing is
read.

`SyntheticApi` answers from the fictitious files committed under
responses/ (responses/index.json): one file, and a second revising its last
two months, each with its `Last-Modified` and ETag, so the tests and sample
data run offline and the same on any day.
"""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from importlib import resources
from typing import Any, Protocol

PAGE = "https://www.matteoiacoviello.com/gpr.htm"
FILE = "https://www.matteoiacoviello.com/gpr_files/data_gpr_export.dta"
#: Who is asking: the plugin and its repository.
USER_AGENT = "open-meridian-plugin-gpr (+https://github.com/open-meridian/plugin-gpr)"
TIMEOUT = 60.0
#: The most of an answer read: the file is under a megabyte.
MOST_BYTES = 16 * 1024 * 1024


class Unreachable(Exception):  # noqa: N818 - what the site was
    """The site could not be asked: no answer, or not in time."""


def _ns(moment: datetime) -> int:
    return int(moment.timestamp() * 1_000_000) * 1000


@dataclass(frozen=True)
class Fetched:
    """One answer, as received."""

    url: str
    status: int
    body: bytes
    fetched_at: datetime
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def etag(self) -> str:
        return self.headers.get("etag", "")

    @property
    def last_modified(self) -> str:
        return self.headers.get("last-modified", "")

    @property
    def last_modified_ns(self) -> int:
        """The file's `Last-Modified` in nanoseconds; 0 where it states none."""
        try:
            return _ns(parsedate_to_datetime(self.last_modified))
        except (TypeError, ValueError):
            return 0

    @property
    def error(self) -> str:
        return f"{self.url} answered {self.status}"


class Api(Protocol):
    mode: str

    async def get(self, url: str, etag: str = "", last_modified: str = "") -> Fetched: ...


def utc_now() -> datetime:
    return datetime.now(UTC)


class LiveApi:
    """The publishers' site itself."""

    mode = "live"

    def __init__(self, now: Callable[[], datetime] = utc_now) -> None:
        self._now = now

    async def get(self, url: str, etag: str = "", last_modified: str = "") -> Fetched:
        return await asyncio.to_thread(self._get, url, etag, last_modified)

    def _get(self, url: str, etag: str, last_modified: str) -> Fetched:
        headers = {"User-Agent": USER_AGENT}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:  # noqa: S310 - the publishers' https address
                body = answer.read(MOST_BYTES + 1)
                status = answer.status
                held = {k.lower(): v for k, v in answer.headers.items()}
        except urllib.error.HTTPError as refused:
            body = refused.read(MOST_BYTES + 1) if refused.fp else b""
            status = refused.code
            held = {k.lower(): v for k, v in (refused.headers or {}).items()}
        except (urllib.error.URLError, TimeoutError, OSError) as failed:
            reason = getattr(failed, "reason", failed)
            raise Unreachable(f"{url}: {type(reason).__name__}") from failed
        if len(body) > MOST_BYTES:
            raise Unreachable(f"{url}: answered more than {MOST_BYTES} bytes")
        return Fetched(url, status, body, self._now(), held)


@dataclass(frozen=True)
class Answer:
    """One committed file and the headers it is served with."""

    body: bytes
    last_modified: str
    etag: str


class SyntheticApi:
    """The files committed under responses/: the file's address answered with
    the answer `revision` names (0 the first file, 1 its revision), 304
    where asked with its ETag; anything else 404."""

    mode = "synthetic"

    def __init__(self, now: Callable[[], datetime] = utc_now, revision: int = 0) -> None:
        self._now = now
        self.revision = revision
        held = resources.files(__package__).joinpath("responses")
        index: dict[str, Any] = json.loads(held.joinpath("index.json").read_text("utf-8"))
        self.answers = [
            Answer(held.joinpath(a["file"]).read_bytes(), a["last_modified"], a["etag"])
            for a in index["answers"][FILE]
        ]
        self.asked: list[tuple[str, str, str]] = []

    async def get(self, url: str, etag: str = "", last_modified: str = "") -> Fetched:
        self.asked.append((url, etag, last_modified))
        at = self._now()
        if url != FILE:
            return Fetched(url, 404, b"Not Found", at)
        answer = self.answers[min(self.revision, len(self.answers) - 1)]
        headers = {"etag": answer.etag, "last-modified": answer.last_modified}
        if etag and etag == answer.etag:
            return Fetched(url, 304, b"", at, headers)
        return Fetched(url, 200, answer.body, at, headers)


def api(synthetic: bool, now: Callable[[], datetime] = utc_now) -> Api:
    return SyntheticApi(now) if synthetic else LiveApi(now)
