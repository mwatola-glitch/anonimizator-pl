"""Runda 16: słowa roli po nazwisku z łącznikiem i miara osób bez wyrazów bez liter (odbiór rundy 15)."""

from anonimizator import anonimizuj
from ocena import _wycieki
from tests.atrapa import AtrapaModelu


def test_slowo_roli_po_lacznik_nie_wchodzi_do_nazwiska():
    # Zestaw trudny 2: „<imię> <nazwisko> - Pełnomocnik” - rola nie jest drugim członem nazwiska.
    result = anonimizuj(["Za Finansującego: Jan Zieliński - Pełnomocnik"], [], AtrapaModelu(lambda *_: []))
    assert result.bramka_ok
    assert result.strony == ["Za Finansującego: [OSOBA 1] - Pełnomocnik"]


def test_miara_osob_pomija_wyrazy_bez_liter():
    # Łącznik w napisie „Jan Zieliński - Grysbet” nie jest wyciekiem, gdy w wyniku stoi jakikolwiek „-”.
    data = {"znika": [{"napis": "Jan Zieliński - Grysbet", "typ": "osoba"}]}
    assert _wycieki("Podpisał [OSOBA 1] - Prezes", data) == []
    assert _wycieki("Podpisał Grysbet - Prezes", data) == ["Jan Zieliński - Grysbet"]
