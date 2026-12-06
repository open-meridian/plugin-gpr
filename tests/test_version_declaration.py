"""The version's declaration as the upload reads it: printed from the
plugin's root, as `meridian-declaration` prints it in the built image, it
carries the interface -- its pages and the tools their routes make -- and
each section of docs/ by its digest and size; and the texts the upload
sends beside it are the files, byte for byte."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from meridian.declaration import main

from gpr import declaration as version

ROOT = Path(__file__).resolve().parents[1]
NAMED = "gpr.declaration:DECLARATION"
SECTIONS = ["overview", "setup", "troubleshooting", "terms", "pages"]


def printed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], *flags: str
) -> object:
    monkeypatch.chdir(ROOT)
    assert main([*flags, NAMED]) == 0
    return json.loads(capsys.readouterr().out)


def test_the_declaration_carries_its_pages_tools_and_documentation(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    declared = printed(monkeypatch, capsys)
    assert isinstance(declared, dict)
    assert [page["title"] for page in declared["interface"]["pages"]] == ["Connection", "Datasets"]
    # The two pages' tools, and the SDK's restore of an archived unit.
    assert {tool["name"] for tool in declared["tools"]} == {
        "read_connection", "read_datasets", "restore_unit"
    }  # fmt: skip
    sections = declared["documentation"]
    assert [section["name"] for section in sections] == SECTIONS
    for section in sections:
        held = (ROOT / "docs" / f"{section['name']}.md").read_bytes()
        assert section["digest"] == f"sha256:{hashlib.sha256(held).hexdigest()}"
        assert section["bytes"] == len(held)


def test_the_texts_uploaded_are_the_files(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    texts = printed(monkeypatch, capsys, "--documentation")
    assert texts == [
        {"section": name, "markdown": (ROOT / "docs" / f"{name}.md").read_text("utf-8")}
        for name in SECTIONS
    ]


def test_sample_data_is_its_only_setting(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """No key and no account: nothing to enter at setup. The files' window
    is the storage kind's, whose settings the SDK declares."""
    declared = printed(monkeypatch, capsys)
    assert isinstance(declared, dict)
    assert [s["name"] for s in declared["settings"]] == ["sample_data"]
    assert not any(s.get("required") for s in declared["settings"])
    assert not declared["secret_settings"]
    (kind,) = declared["storage"]["record_kinds"]
    assert (kind["name"], kind["window_days"]) == ("responses", 3650)


def test_the_port_is_fixed() -> None:
    interface = version.DECLARATION.interface
    assert interface is not None
    assert interface.port == version.PORT == 8000
