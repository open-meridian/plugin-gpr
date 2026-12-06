"""The two pages under Manage, and their read tools: what each shows, to
whom, that a tool answers what its page shows, the citation with the last
download's date, a missing record and a file not read named, and that no
level is shown."""

from __future__ import annotations

import asyncio
from pathlib import Path

from meridian.testing import PageClient

from gpr import dta
from gpr.api import SyntheticApi
from gpr.page import CONNECTION, DATASETS, hold, pages

from conftest import GPR_MONTHLY, INDEX, Clock, Older, feed, lake, want


def _client(tmp: Path, held: bool = True, api: object = None) -> PageClient:
    work = feed(tmp, lake(held), api=api)

    async def run() -> None:
        await work.check()
        if held:
            await work.on_observations_wanted(want("w-day", [INDEX], day="2026-11-01"))
            await work.on_observations_wanted(want("w-standing", [INDEX], standing=True))

    asyncio.run(run())
    hold(work)
    return PageClient(pages)


def _levels() -> list[str]:
    """Every level the sample's first file states, as recorded: none may show."""
    return [str(v) for v in dta.levels(dta.read(SyntheticApi().answers[0].body)).values()]


def test_each_page_is_managed_alone(tmp_path: Path) -> None:
    client = _client(tmp_path)
    served = {(r.page.path, r.level): r.response.status for r in client.every_page()}
    assert served == {
        (CONNECTION, "admin"): 200,
        (CONNECTION, "write"): 403,
        (CONNECTION, "read"): 403,
        (DATASETS, "admin"): 200,
        (DATASETS, "write"): 403,
        (DATASETS, "read"): 403,
    }
    # No level on any page: the index's levels are the reading roles' to show.
    client.assert_no_account_data(*_levels())


def test_connection_says_how_the_file_is_read_and_cites_it(tmp_path: Path) -> None:
    text = _client(tmp_path).get(CONNECTION, "admin").text
    assert text.index("<h2>Key</h2>") < text.index("<tr data-file>") < text.index("<h2>Limits")
    assert "<h2>Sessions</h2>" not in text
    assert "36 months, 2024-01 to 2026-12" in text and "Stata 118" in text
    assert "Tue, 01 Dec 2026 14:00:00 GMT" in text
    assert "Measuring Geopolitical Risk" in text
    assert "Data downloaded from https://www.matteoiacoviello.com/gpr.htm on 2026-12-06." in text
    # Cut to one line in the row, the citation is whole in its details.
    assert 'aria-label="Details of Citation"' in text
    assert "<tr data-pace>" in text and "Does not stream" in text
    assert 'href="/.meridian/ui/0.13.0/meridian.css"' in text


def test_datasets_lists_the_dataset_and_the_index(tmp_path: Path) -> None:
    client = _client(tmp_path)
    text = client.get(DATASETS, "admin").text
    tabs = ["Served <span", "Wants <span", ">Terms</a>"]
    assert [text.index(t) for t in tabs] == sorted(text.index(t) for t in tabs)
    assert GPR_MONTHLY in text and "<h2>Subjects</h2>" in text
    assert "symbol: GPR@gpr" in text and f"<code>{INDEX}</code>" in text
    terms = client.get(DATASETS, "admin", view="terms").text
    assert "Creative Commons BY" in terms and "Federal Reserve Board" in terms
    wants = client.get(DATASETS, "admin", view="wants").text
    assert wants.count("<tr><td><code>") == 2


def test_a_missing_record_is_named(tmp_path: Path) -> None:
    client = _client(tmp_path, held=False)
    connection = client.get(CONNECTION, "admin").text
    assert "Waiting for its record" in connection
    datasets = client.get(DATASETS, "admin").text
    assert "waiting for its record" in datasets and "data-waiting" in datasets


def test_a_file_not_read_is_said(tmp_path: Path) -> None:
    client = _client(tmp_path, api=Older(Clock()))
    text = client.get(CONNECTION, "admin").text
    assert "data-refused" in text and "release 117" in text and "File not read" in text


def test_each_tool_answers_what_its_page_shows(tmp_path: Path) -> None:
    client = _client(tmp_path)
    connection = client.call_tool("read_connection").data
    assert connection["mode"] == "Sample data" and connection["file"]["months"] == 36
    assert "2026-12-06" in connection["citation"]
    datasets = client.call_tool("read_datasets").data
    assert [s["dataset"] for s in datasets["served"]] == [GPR_MONTHLY]
    assert datasets["index"]["instrument_id"] == INDEX and len(datasets["wants"]) == 2
