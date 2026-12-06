"""The catalogue, from code, as the deployment approves it."""

from __future__ import annotations

from meridian.plugin.v1 import operations_pb2 as ops

from gpr.declaration import DECLARATION
from gpr.declared import TERMS


def test_one_dataset_of_the_publishers_figures() -> None:
    (monthly,) = DECLARATION.catalogue
    assert monthly.key == "gpr_monthly"
    assert list(monthly.data_types) == ["meridian.v1.DerivedSeries"]
    assert monthly.vendor == "Dario Caldara and Matteo Iacoviello (matteoiacoviello.com)"
    assert [ops.ObservationMode.Name(m) for m in monthly.modes] == [
        "OBSERVATION_MODE_PUSH", "OBSERVATION_MODE_PULL"
    ]  # fmt: skip
    # A month's cadence; from January 1985, and New York's day.
    assert monthly.cadence == 2_592_000 and monthly.history == 15_313
    assert monthly.day_time_zone == "America/New_York" and not monthly.calendar_id
    assert not monthly.venue_id and monthly.gap_recovery == "backfill"


def test_the_terms_and_citation_in_words_and_no_licence() -> None:
    (monthly,) = DECLARATION.catalogue
    assert monthly.terms_and_pricing == TERMS and len(TERMS) <= 2000
    assert "Creative Commons BY" in TERMS and "112(4), pp. 1194-1225" in TERMS
    assert "https://www.matteoiacoviello.com/gpr.htm on <date>" in TERMS
    assert "Not affiliated with or endorsed by the authors or the Federal Reserve Board" in TERMS


def test_the_files_are_kept_in_storage_and_sample_data_is_the_only_setting() -> None:
    assert DECLARATION.storage is not None
    assert [k.name for k in DECLARATION.storage.kinds] == ["responses"]
