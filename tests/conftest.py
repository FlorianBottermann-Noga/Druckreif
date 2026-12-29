"""Unter Windows dieselbe Satz-Laufzeit wie im Programm (gtk/, fontconfig/).

Die CI setzt DRUCKREIF_LAUFZEIT auf den gebauten Programmordner, bevor die
Tests WeasyPrint laden.
"""

import os

import pytest

if os.name == "nt":
    from druckreif.programm import satzumgebung_einrichten

    satzumgebung_einrichten()


@pytest.fixture(autouse=True)
def datenordner(tmp_path, monkeypatch):
    """Jeder Test mit eigenem, leerem Daten- und Eingangsordner."""
    monkeypatch.setenv("DRUCKREIF_DATEN", str(tmp_path / "daten"))
    monkeypatch.setenv("DRUCKREIF_EINGANG", str(tmp_path / "eingang"))
    (tmp_path / "eingang").mkdir()
    return tmp_path


@pytest.fixture()
def client():
    from druckreif.app import erzeuge

    app = erzeuge()
    app.testing = True
    return app.test_client()
