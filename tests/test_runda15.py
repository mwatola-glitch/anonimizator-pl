"""Regresje rundy 15 na przykładach z kontraktu."""

import re

from anonimizator import anonimizuj
from anonimizator.osoby import _is_name_form
from tests.atrapa import AtrapaModelu


def test_w1_formy_imion_w_poręczeniu():
    text = (
        "poręczenie Andrzeja Zielińskiego, Macieja Zielińskiego oraz "
        "Agnieszce Zielińskiej i Oldze Zielińskiej przekazano."
    )
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert re.fullmatch(
        r"poręczenie \[OSOBA \d+\], \[OSOBA \d+\] oraz "
        r"\[OSOBA \d+\] i \[OSOBA \d+\] przekazano\.",
        result.strony[0],
    )


def test_w1_formy_imion_na_j_i_obocznosci():
    assert all(
        _is_name_form(form)
        for form in ("Andrzeja", "Andrzejowi", "Andrzejem", "Macieja", "Maciejowi", "Maciejem")
    )
    assert all(_is_name_form(form) for form in ("Agnieszce", "Oldze"))


def test_w2_nazwisko_i_imie_w_tabeli_tabulatorowej():
    text = "4\tZielińska\tAnna\tCzłonek Zarządu\tobecna\n6\tZieliński-Grysbet\tJan\tProkurent\t...."
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert re.fullmatch(
        r"4\t\[OSOBA \d+\](?:\t\[OSOBA \d+\])?\tCzłonek Zarządu\tobecna\n"
        r"6\t\[OSOBA \d+\](?:\t\[OSOBA \d+\])?\tProkurent\t\.\.\.\.",
        result.strony[0],
    )


def test_w2b_nazwisko_i_imie_w_tabeli_srednikowej():
    text = "Zielińska;Anna;Członek Zarządu\nZieliński;Jan;Prokurent"
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert re.fullmatch(
        r"\[OSOBA \d+\](?:;\[OSOBA \d+\])?;Członek Zarządu\n"
        r"\[OSOBA \d+\](?:;\[OSOBA \d+\])?;Prokurent",
        result.strony[0],
    )


def test_w3_nazwisko_dwuczlonowe_po_imieniu():
    text = (
        "REPREZENTOWANĄ PRZEZ JANA ZIELIŃSKIEGO - GRYSBETA ORAZ "
        "Jana Zielińskiego - Grysbeta"
    )
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert re.fullmatch(
        r"REPREZENTOWANĄ PRZEZ \[OSOBA \d+\] ORAZ \[OSOBA \d+\]",
        result.strony[0],
    )


def test_w3k_nazwisko_zlaczone_z_rolem_pozostaje_bez_zmian():
    text = "Jan Zieliński - Prezes Zarządu"
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == ["[OSOBA 1] - Prezes Zarządu"]


def test_w4_nazwy_organow_spolki_pozostaja():
    text = "Członek Rady Nadzorczej oraz Przewodniczący Rady Nadzorczej podpisali."
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == [text]


def test_w5_fragmenty_modelu_niezgodne_z_typem_sa_odrzucone():
    text = (
        "Godzina 09:41:07. SPRAWOZDANIE FINANSOWE ZA ROK OBROTOWY 2095. "
        "Wspólnik posiadający 300 udziałów (60 kapitału zakładowego). "
        "Do wiadomości Urzędu Skarbowego Grysbetowo-Północ. "
        "Spory rozstrzyga Sąd Okręgowy w Grysbetowie. Dane do BIK."
    )
    fragments = [
        {"tekst": "09:41:07", "typ": "numer"},
        {"tekst": "SPRAWOZDANIE FINANSOWE ZA ROK OBROTOWY 2095", "typ": "numer"},
        {"tekst": "300 udziałów (60 kapitału zakładowego)", "typ": "numer"},
        {"tekst": "Urzędu Skarbowego Grysbetowo-Północ", "typ": "adres"},
        {"tekst": "Grysbetowie", "typ": "adres"},
        {"tekst": "BIK", "typ": "firma"},
    ]
    result = anonimizuj(
        [text], [], AtrapaModelu(lambda chunk, *_: [item for item in fragments if item["tekst"] in chunk]),
    )

    assert result.bramka_ok
    assert result.strony == [text]
    assert result.raport["odrzucone_niezgodne_z_typem"] + result.raport["odrzucone_terminy"] == 6
