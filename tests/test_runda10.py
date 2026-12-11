"""Regresje rundy 10 na przykładach z kontraktu."""

import re

from anonimizator import anonimizuj
from tests.atrapa import AtrapaModelu


def test_w1a_imie_z_inicjalem_w_nazwie_fundacji_i_udzialowcu():
    text = "Wspólnicy: Fundacja Rodzinna Jana W. Zielińskiego 15,65%, Anna Zielińska 10,00%."
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert re.fullmatch(
        r"Wspólnicy: Fundacja Rodzinna \[OSOBA \d+\] 15,65%, \[OSOBA \d+\] 10,00%\.",
        result.strony[0],
    )
    assert not any(value in result.strony[0] for value in ("Jana", "W.", "Zieli", "Anna"))


def test_w1b_imie_z_inicjalem_po_etykiecie():
    result = anonimizuj(
        ["Pełnomocnik: Jan W. Zieliński, prezes zarządu."], [],
        AtrapaModelu(lambda *_: []),
    )

    assert result.bramka_ok
    assert result.strony == ["Pełnomocnik: [OSOBA 1], prezes zarządu."]


def test_w1c_inicjal_po_drugim_imieniu():
    result = anonimizuj(
        ["Podpisali: Anna M. Zielińska oraz Jan Zieliński."], [],
        AtrapaModelu(lambda *_: []),
    )

    assert result.bramka_ok
    assert re.fullmatch(r"Podpisali: \[OSOBA \d+\] oraz \[OSOBA \d+\]\.", result.strony[0])


def test_w2_koncowka_firmy_po_laczniku_jest_zamieniana():
    text = (
        "GRYSBET Sp. z o.o. zawarła umowę z Grysbet- Plast o wartości 1 000 000,00 zł. "
        "Nazwa Grysbet- Plast w rejestrze REGON."
    )
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == [
        "[FIRMA 1] zawarła umowę z [FIRMA 1] o wartości 1 000 000,00 zł. "
        "Nazwa [FIRMA 1] w rejestrze REGON."
    ]


def test_w2k1_lacznik_oddzielony_spacja_nie_jest_czescia_firmy():
    result = anonimizuj(["GRYSBET Sp. z o.o. - Zarząd spółki"], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == ["[FIRMA 1] - Zarząd spółki"]


def test_w2k2_lacznik_po_formie_prawnej_nie_jest_czescia_firmy():
    result = anonimizuj(["GRYSBET Sp. z o.o.-Wschód"], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == ["[FIRMA 1]-Wschód"]


def test_w3a_telefon_z_zerem_po_etykiecie_telefon():
    result = anonimizuj(
        ["Z TYTUŁEM WYKONAWCZYM: NIE TELEFON: 0229604010 R"], [],
        AtrapaModelu(lambda *_: []),
    )

    assert result.bramka_ok
    assert result.strony == ["Z TYTUŁEM WYKONAWCZYM: NIE TELEFON: [TELEFON] R"]


def test_w3b_telefony_z_zerem_po_etykietach_tel_i_fax():
    result = anonimizuj(["tel. 022 960 40 10, fax 0229604010"], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == ["tel. [TELEFON], fax [TELEFON]"]


def test_w3k_telefon_z_zerem_bez_etykiety_pozostaje():
    text = "Numer referencyjny 0229604010."
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == [text]


def test_w4_fragmenty_modelu_wskaznikow_sa_odrzucone():
    text = "zysk netto 12,1 mln zł i płynność bieżąca 1,23 oraz wskaźnik 0,87"

    def fragments(chunk, *_):
        return [
            {"tekst": value, "typ": "numer"}
            for value in ("1,23", "0,87")
            if value in chunk
        ]

    result = anonimizuj([text], [], AtrapaModelu(fragments))

    assert result.bramka_ok
    assert result.strony == [text]
    assert result.raport["odrzucone_niezgodne_z_typem"] == 2


def test_w5_fragmenty_modelu_krocej_niz_numer_telefonu_sa_odrzucone():
    text = "wniosek z 2096 roku, aneks 4512"

    def fragments(chunk, *_):
        return [
            {"tekst": value, "typ": "telefon"}
            for value in ("2096", "4512")
            if value in chunk
        ]

    result = anonimizuj([text], [], AtrapaModelu(fragments))

    assert result.bramka_ok
    assert result.strony == [text]
    assert result.raport["odrzucone_niezgodne_z_typem"] == 2
