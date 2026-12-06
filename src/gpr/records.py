"""The typed records the pages answer, for a person's page and an agent's
tool alike: the data role's common records (`meridian.roles.data`), each
extended with the index's own fields -- Connection's **File** and
**Citation**, and Datasets' **Index** and **Lag**. The Connection tab is
`read_connection`, the Datasets tab `read_datasets`, each answering what its
page shows.

A data plugin's pages show its connection and its datasets, never the data:
the index's levels are the reading roles' to show. So neither record holds a
level; each says how the file was read and what the plugin serves of it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from meridian.roles import data


@dataclass(frozen=True)
class FileRead:
    """The publishers' file as last read: its address, state, when it was
    last downloaded, its `Last-Modified` and ETag, its release, the months
    it states and the first and last, why it was not read where it was
    not, and the last error."""

    address: str
    state: str
    downloaded_at: str = ""
    last_modified: str = ""
    etag: str = ""
    release: int = 0
    months: int = 0
    first_month: str = ""
    last_month: str = ""
    refused: str = ""
    not_modified: int = 0
    last_error: str = ""


@dataclass(frozen=True)
class ConnectionRead(data.ConnectionRead):
    """Connection's common fields, then the index's: the head's status and
    what it means, where it reads, the last check, the file, the citation
    with the last download's date, and the files kept."""

    state: str = ""
    said: str = ""
    source: str = ""
    checked_at: str = ""
    file: FileRead | None = None
    citation: str = ""
    responses_kept: int = 0
    kept_for: str = ""


@dataclass(frozen=True)
class IndexRead:
    """The index as the plugin resolves it: its identifier, the deployment's
    record or why there is none, the months recorded for the first time and
    the revisions recorded since start."""

    identifier: str
    description: str
    instrument_id: str = ""
    miss: str = ""
    recorded: int = 0
    revised: int = 0


@dataclass(frozen=True)
class LagRead:
    """A dataset's lag: how long after the file's `Last-Modified` the plugin
    recorded its levels, for files read while it ran -- the median and the
    longest, in seconds and in words -- and how many levels."""

    dataset: str
    levels: int = 0
    median_seconds: int = 0
    longest_seconds: int = 0
    median: str = ""
    said: str = ""


@dataclass(frozen=True)
class DatasetsRead(data.DatasetsRead):
    """Datasets' common fields, then the index's: the publishers' terms in
    words, the index's record ("Index"), and the lag ("Lag")."""

    served: list[data.Served] = field(default_factory=list)
    wants: list[data.WantHeard] = field(default_factory=list)  # type: ignore[assignment]
    terms: str = ""
    index: IndexRead | None = None
    lag: list[LagRead] = field(default_factory=list)
