"""The plugin's pages, under Manage alone: the data role's common pages,
Connection and Datasets, each also a read tool for agents on the
deployment's MCP under the role's names (`read_connection`,
`read_datasets`). Each record is the role's (`meridian.roles.data`),
extended with the index's fields; each template is the role's, with the
index's nuance at its blocks or, for the Datasets tabs, its sections in its
order.

A data plugin shows its connectivity, its datasets and how its subject
resolves, and no data:

- **Connection** (`/`): "Key" -- the mode (Live or Sample data), no key
  needed, and the **File** (its state, last download, `Last-Modified`,
  release and months) and the **Citation** with the last download's date;
  "Limits and use" -- one conditional request a day; "Stream": it does not
  stream.
- **Datasets** (`/datasets`): the role's sections as tabs, one shown at a
  time (`?view=`): "Served" (with **Lag** as a column, and the role's
  "Subjects" with the index's record or why it waits), "Wants" and
  **Terms**.

Neither shows a level. Settings change through core's tools; the pages
hold no actions.
"""

from __future__ import annotations

import statistics
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import meridian
from meridian.roles import data

from . import records
from .api import FILE, PAGE
from .declared import CATALOGUE, GPR_MONTHLY, TERMS
from .feed import DESCRIPTION, IDENTIFIER, Feed, Status, downloaded_on

TITLE = "Geopolitical Risk Index"
#: The kit these pages are built on.
KIT = "0.13.0"

pages = meridian.Pages(TITLE, templates=Path(__file__).parent / "templates", kit=KIT)

CONNECTION = "/"
DATASETS = "/datasets"

#: The Datasets page's tabs, one shown at a time (`?view=`), the first by default.
VIEWS = ("served", "wants", "terms")
#: How many wants the Datasets tab lists; read_datasets answers every one held.
SHOWN_WANTS = 3
#: The citation the publishers ask for, with the day the file was downloaded.
CITATION = (
    'Caldara, Dario and Matteo Iacoviello (2022), "Measuring Geopolitical Risk," American '
    "Economic Review, 112(4), pp. 1194-1225. Data downloaded from {page} on {day}."
)

_held: dict[str, Feed] = {}


def hold(feed: Feed) -> None:
    """The feed the pages read, once the plugin has registered."""
    _held["feed"] = feed


def _status() -> tuple[Status, Feed | None]:
    feed = _held.get("feed")
    return (feed.status if feed is not None else Status(), feed)


def _iso(moment: datetime | None) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds") if moment else ""


def _mode(status: Status) -> str:
    return "Sample data" if status.mode == "synthetic" else "Live"


def _identifier() -> str:
    scheme, value, source = IDENTIFIER
    return f"{scheme}: {value}@{source}"


def _state(status: Status) -> tuple[str, str, str]:
    """The head's status: its state, what it means, and its detail."""
    if status.refused:
        return "error", "File not read", status.refused
    if status.error and status.read_at is None:
        return "error", "Not answering", status.error
    if status.error:
        return "warn", "Answering", status.error
    if status.read_at is None:
        return "busy", "Reading the file", ""
    if status.miss:
        return (
            "warn",
            "Waiting for its record",
            f"The deployment holds no record for {_identifier()}: its levels wait",
        )
    return "ok", "Sample data" if status.mode == "synthetic" else "Answering", ""


def citation(status: Status) -> str:
    day = downloaded_on(status)
    return CITATION.format(page=PAGE, day=day or "<date>")


def _file(status: Status) -> records.FileRead:
    if status.refused:
        state = "Not read"
    elif status.error and status.read_at is None:
        state = "Failing"
    else:
        state = "Not read yet" if status.read_at is None else "Answering"
    return records.FileRead(
        address=FILE,
        state=state,
        downloaded_at=_iso(status.downloaded_at),
        last_modified=status.last_modified,
        etag=status.etag,
        release=status.release,
        months=status.months,
        first_month=f"{status.first_month:%Y-%m}" if status.first_month else "",
        last_month=f"{status.last_month:%Y-%m}" if status.last_month else "",
        refused=status.refused,
        not_modified=status.not_modified,
        last_error=status.error,
    )


def connection_read(status: Status, feed: Feed | None) -> records.ConnectionRead:
    state, said, _ = _state(status)
    kept = feed.raw.keys() if feed is not None else []
    window = ""
    if feed is not None and feed.raw.granted:
        window = "in the storage the deployment grants, as its responses settings say"
    elif feed is not None:
        window = "in a directory of the plugin's own: this deployment grants no storage"
    return records.ConnectionRead(
        mode=_mode(status),
        credentials=[],
        entitled_at_vendor="The global index, monthly from 1985",
        limit=(
            "No published limit; this plugin asks once a day, and only for a file changed "
            "since the one it recorded"
        ),
        calls=status.fetches,
        rate_limited=0,
        last_call_at=_iso(status.checked_at),
        last_error=status.error,
        sessions=None,
        state=state,
        said=said,
        source=("The files committed with the plugin" if status.mode == "synthetic" else FILE),
        checked_at=_iso(status.checked_at),
        file=_file(status),
        citation=citation(status),
        responses_kept=len(kept),
        kept_for=window,
    )


def _duration(seconds: int) -> str:
    hours, rest = divmod(max(seconds, 0), 3600)
    return f"{hours} h {rest // 60:02d} m"


def lag_read(status: Status, dataset: str) -> records.LagRead:
    lags = status.lags
    if not lags:
        return records.LagRead(dataset=dataset, said="No file has been recorded since the start")
    median, longest = int(statistics.median(lags)), max(lags)
    return records.LagRead(
        dataset=dataset,
        levels=len(lags),
        median_seconds=median,
        longest_seconds=longest,
        median=f"{_duration(median)} median",
        said=f"{_duration(median)} median, {_duration(longest)} longest, of {len(lags)} levels",
    )


def datasets_read(status: Status, feed: Feed | None) -> records.DatasetsRead:
    instance = feed.plugin.identity.instance_id if feed is not None else "gpr"
    return records.DatasetsRead(
        served=data.served(
            CATALOGUE,
            instance,
            feed.wants if feed is not None else None,
            "Yes: the global index, monthly from 1985",
        ),
        wants=list(data.want_rows(feed.wants)) if feed is not None else [],
        reads_instruments=True,
        terms=TERMS,
        index=records.IndexRead(
            identifier=_identifier(),
            description=DESCRIPTION,
            instrument_id=status.instrument_id,
            miss=status.miss,
            recorded=status.recorded,
            revised=status.revised,
        ),
        lag=[lag_read(status, f"{instance}:{GPR_MONTHLY}")],
    )


def figures(status: Status, feed: Feed | None) -> list[meridian.Figure]:
    """The data role's figures, in its order (`meridian.roles.data`)."""
    state, said, why = _state(status)
    if status.mode == "synthetic" and state == "ok":
        connection: Any = "Sample data"
    elif state in ("error", "warn"):
        connection = meridian.Figure(
            "", said, state="error" if state == "error" else "warn", why=why[:200]
        )
    else:
        connection = "Answering"
    last = feed.wants.counts.last_ns if feed is not None else 0
    return data.figures(
        connection=connection,
        entitled_at_vendor="1 of 1 datasets",
        stream="Does not stream",
        last_recorded=(datetime.fromtimestamp(last / 10**9, UTC) if last else None),
        rate_use="one request a day",
    )


def _moment(value: str) -> str:
    """An ISO moment as a person reads it, to the minute in UTC."""
    if not value:
        return ""
    return datetime.fromisoformat(value).astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


pages.environment.filters["moment"] = _moment


@pages.page(
    CONNECTION,
    "Connection",
    levels="admin",
    answers=records.ConnectionRead,
    name="read_connection",
    description=(
        "How this plugin reads the Caldara-Iacoviello Geopolitical Risk Index, as every data "
        "plugin's Connection answers it: the mode (Live or Sample data), that no key is "
        "needed, what the file serves, the requests made, the last call and why it failed if "
        "it did; it does not stream. Then the index's own: the file with its state, last "
        "download, Last-Modified, ETag, release and months, why it was not read if it was "
        "not, the citation the publishers ask for with the last download's date, and how "
        "many files are kept. No level."
    ),
)
async def connection(request: meridian.Request) -> meridian.Response:
    status, feed = _status()
    read = connection_read(status, feed)
    return pages.answer("connection.html", read, detail=_state(status)[2])


@pages.page(
    DATASETS,
    "Datasets",
    levels="admin",
    answers=records.DatasetsRead,
    name="read_datasets",
    description=(
        "What this plugin serves the lake, as every data plugin's Datasets answers it: "
        "gpr_monthly as the catalogue declares it (the global index's monthly level as its "
        "publishers' figure, pushed as the file changes and pulled when wanted; New York's "
        "day; no calendar), whether a deployment admin has licensed it, what it recorded and "
        "declined; the standing wants it keeps current and the wants it answered. Then the "
        "index's own: the publishers' terms and citation in words, the lag from the file's "
        "Last-Modified to recording, and the index's record (symbol: GPR@gpr) or why its "
        "levels wait, with the months recorded and the revisions since start. No level."
    ),
)
async def datasets(request: meridian.Request) -> meridian.Response:
    status, feed = _status()
    read = datasets_read(status, feed)
    asked = request.query.get("view", "")
    view = asked if asked in VIEWS else VIEWS[0]
    drawn = read if request.tool_name else replace(read, wants=read.wants[:SHOWN_WANTS])
    return pages.answer(
        "datasets.html",
        drawn,
        view=view,
        state=_state(status),
        checked_at=_iso(status.checked_at),
        wants=len(read.wants),
    )
