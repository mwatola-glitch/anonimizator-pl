"""Regresje rundy 11 na przykładach z kontraktu."""

import re

from anonimizator import anonimizuj
from ocena import _wycieki
from tests.atrapa import AtrapaModelu


def test_w1a_pola_odpisu_krs_wersalikami_sa_osobami():
    text = "2. Nazwisko: ZIELIŃSKA   Imiona: ANNA MARIA   Funkcja: Członek Zarządu"
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert re.fullmatch(
        r"2\. Nazwisko: \[OSOBA \d+\]   Imiona: \[OSOBA \d+\]   Funkcja: Członek Zarządu",
        result.strony[0],
    )


def test_w1b_nazwisko_i_imiona_z_numerem_pozycji_sa_osobami():
    text = (
        "1.Nazwisko / Nazwa lub firma 1 - ZIELIŃSKI\n"
        "2.Imiona 1 - JAN\n"
        "3.Numer PESEL/REGON 1 - ****"
    )
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert re.fullmatch(
        r"1\.Nazwisko / Nazwa lub firma 1 - \[OSOBA \d+\]\n"
        r"2\.Imiona 1 - \[OSOBA \d+\]\n"
        r"3\.Numer PESEL/REGON 1 - \*\*\*\*",
        result.strony[0],
    )


def test_w1c_pole_z_forma_prawna_jest_firma_a_nie_osoba():
    result = anonimizuj(
        ["Nazwisko: GRYSBET S.A.   Imiona: ANNA MARIA"], [],
        AtrapaModelu(lambda *_: []),
    )

    assert result.bramka_ok
    assert re.fullmatch(
        r"Nazwisko: \[FIRMA \d+\]   Imiona: \[OSOBA \d+\]",
        result.strony[0],
    )


def test_w2_fundacja_rodzinna_w_odmianach_jest_firma():
    text = (
        "Udziałowcy: Fundacja Rodzinna Zielińskich, 120 udziałów; "
        "Fundacji Rodzinnej Zielińskich przysługuje dywidenda."
    )
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert re.fullmatch(
        r"Udziałowcy: \[FIRMA \d+\], 120 udziałów; "
        r"\[FIRMA \d+\] przysługuje dywidenda\.",
        result.strony[0],
    )


def test_w3_adres_bez_kodu_pocztowego():
    text = "Siedziba: ul. Lipowa 4 lok. 12, a oddział przy al. Grysbetowskiej 15."
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == ["Siedziba: [ADRES], a oddział przy [ADRES]."]


def test_w4_sygnatury_sadowe():
    result = anonimizuj(
        ["Sygnatura akt VIII GNc 3317/26 oraz I C 12/26."], [],
        AtrapaModelu(lambda *_: []),
    )

    assert result.bramka_ok
    assert result.strony == ["Sygnatura akt [NUMER] oraz [NUMER]."]


def test_w5_numery_dokumentow_bez_etykiety():
    text = "Faktury FV/2095/08/0192 i WZ/412/2095, zlecenie 1204/PN/2095, karta KL-2095-00412."
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == ["Faktury [NUMER] i [NUMER], zlecenie [NUMER], karta [NUMER]."]


def test_w6_telefon_stacjonarny_bez_etykiety():
    result = anonimizuj(
        ["Biuro: 22 960 40 33 (sekretariat)."], [],
        AtrapaModelu(lambda *_: []),
    )

    assert result.bramka_ok
    assert result.strony == ["Biuro: [TELEFON] (sekretariat)."]


def test_k1_kwoty_standardy_daty_i_kody_pozostaja():
    text = (
        "Kwota 22 960 403,00 zł; wartość 363 973 420; ISO/IEC 27001; "
        "PN-EN 1090-2; COVID-19; art. 481 § 2 k.c.; data 2095-08-01."
    )
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == [text]


def test_z7_miara_osob_pomija_inicjaly_i_zwroty():
    data = {
        "znika": [
            {"napis": "Grzegorz A. Wiśniowolski", "typ": "osoba"},
            {"napis": "panem Wiśniowolskim", "typ": "osoba"},
        ]
    }
    text = "Podpisał [OSOBA 1]; S.A. zatwierdziła; z panem [OSOBA 1]."

    assert _wycieki(text, data) == []
    assert _wycieki(text + " Grzegorz", data) == ["Grzegorz A. Wiśniowolski"]


def test_odbior_nazwisko_zawierajace_litery_formy_prawnej():
    # Odbiór rundy 11: forma prawna sprawdzana jako podnapis odrzucała nazwiska z „as”, „sa”, „ab”.
    text = "2. Nazwisko: TRZASKA   Imiona: ANNA   Prokura samodzielna"
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))
    assert result.bramka_ok
    assert re.fullmatch(r"2\. Nazwisko: \[OSOBA \d+\]   Imiona: \[OSOBA \d+\]   Prokura samodzielna", result.strony[0])


def test_odbior_telefon_stacjonarny_przed_przecinkiem():
    # Odbiór rundy 11: zlecenie wykluczało każdy przecinek po numerze, a chodziło o przecinek dziesiętny.
    result = anonimizuj(["kontakt: 22 960 40 33, e-mail w stopce"], [], AtrapaModelu(lambda *_: []))
    assert result.bramka_ok
    assert result.strony == ["kontakt: [TELEFON], e-mail w stopce"]
