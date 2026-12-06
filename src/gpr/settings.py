"""The plugin's settings, declared to the SDK, and what it makes of them.

The index's file needs no key and no account, so the plugin's only setting
is the data role's sample data:

- `sample_data` -- a developer's setting: the fictitious files committed
  under responses/ in place of the publishers' file, for trying the plugin
  offline.

The SDK declares the storage's two settings from the declaration's kind:
`responses_window_days` and `responses_past_window`. Their names are the
SDK's, and read here only.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import meridian

from .raw import DEFAULT_WINDOW_DAYS, RESPONSES

SAMPLE_DATA = "sample_data"
WINDOW = f"{RESPONSES}_window_days"
PAST_WINDOW = f"{RESPONSES}_past_window"


@meridian.settings
class Declared:
    """The settings as declared, in the data role's order."""

    sample_data: bool = meridian.sample_data(
        description=(
            "Serve the files committed with the plugin instead of reading the publishers' file: "
            "a fictitious index of 36 months in the file's own layout, and a second file "
            "revising its last two months. Development deployments only."
        )
    )


DECLARED = Declared


@dataclass(frozen=True)
class Config:
    sample_data: bool = False
    window_days: int = DEFAULT_WINDOW_DAYS
    past_window: str = "kept"


def config_from(values: Mapping[str, object]) -> Config:
    """The configuration a delivery of the settings says."""
    window = values.get(WINDOW)
    past = values.get(PAST_WINDOW)
    return Config(
        sample_data=values.get(SAMPLE_DATA) is True,
        window_days=window if isinstance(window, int) and window > 0 else DEFAULT_WINDOW_DAYS,
        past_window=past if isinstance(past, str) and past else "kept",
    )
