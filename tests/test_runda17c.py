"""Runda 17c: spójnik wersalikami nie jest imieniem, sąd i urząd nie są nazwiskiem (zestaw trudny 2 po rundzie 17)."""

from anonimizator import anonimizuj
from tests.atrapa import AtrapaModelu


def _a(tekst):
    result = anonimizuj([tekst], [], AtrapaModelu(lambda *_: []))
    assert result.bramka_ok
    return result.strony[0]


def test_nazwy_sadow_wersalikami_po_spojniku_zostaja():
    tekst = "SPORY ROZSTRZYGA SĄD REJONOWY W GRYSBETOWIE LUB SĄD OKRĘGOWY W GRYSBETOWIE, ZGODNIE Z WŁAŚCIWOŚCIĄ."
    assert _a(tekst) == tekst


def test_urzad_po_spojniku_zostaje():
    tekst = "Kopię otrzymuje Zarząd ORAZ Urząd Skarbowy w Grysbetowie."
    assert _a(tekst) == tekst


def test_kontrola_osoba_wersalikami_nadal_wykrywana():
    assert _a("PODPISAŁ JAN ZIELIŃSKI PREZES ZARZĄDU") == "PODPISAŁ [OSOBA 1] PREZES ZARZĄDU"
