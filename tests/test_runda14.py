"""Regresje rundy 14 na przykładach z kontraktu."""

from anonimizator import anonimizuj
from tests.atrapa import AtrapaModelu


def test_w1_dopasowanie_przecinajace_chronione_zakresy_jest_pominiete():
    text = "Okres: 2022-01-01- 2023-01-01-\n2019-12-31 2020-12-31"
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == [text]


def test_w2_jednoliterowy_alias_firmy_nie_zmienia_skrotu_prawnego():
    text = "Powód E. sp. z o.o. wniósł skargę na podstawie art. 39814 k.p.c. oraz pkt E. regulaminu."
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == [
        "Powód [FIRMA 1] wniósł skargę na podstawie art. 39814 k.p.c. oraz pkt E. regulaminu."
    ]


def test_w3a_rola_strony_odcina_sie_od_aliasu_firmy():
    result = anonimizuj(
        ["Pozwany GRYSBET Sp. z o.o. (dalej: GRYSBET) zapłaci."],
        [], AtrapaModelu(lambda *_: []),
    )

    assert result.bramka_ok
    assert result.strony == ["Pozwany [FIRMA 1] (dalej: [FIRMA 1]) zapłaci."]


def test_w3b_rola_strony_odcina_alias_w_cudzyslowie():
    result = anonimizuj(
        ["Pozwany GRYSBET Sp. z o.o. (dalej: „GRYSBET”) zapłaci."],
        [], AtrapaModelu(lambda *_: []),
    )

    assert result.bramka_ok
    assert result.strony == ["Pozwany [FIRMA 1] (dalej: „[FIRMA 1]”) zapłaci."]


def test_w4_telefon_po_etykiecie_kontakt_jest_zamieniany():
    result = anonimizuj(
        ["Kolejny kontakt: 450 534 118."], [],
        AtrapaModelu(lambda *_: []),
    )

    assert result.bramka_ok
    assert result.strony == ["Kolejny kontakt: [TELEFON]."]
