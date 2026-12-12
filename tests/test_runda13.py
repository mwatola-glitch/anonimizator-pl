"""Regresje rundy 13 na przykładach z kontraktu."""

from anonimizator import anonimizuj
from anonimizator import osoby
from tests.atrapa import AtrapaModelu


def test_w1_fragment_osoby_z_malym_wyrazem_jest_odrzucony():
    text = "Dane: Nazwa lub firma oraz adres."
    model = AtrapaModelu(
        lambda chunk, *_: [
            {"tekst": "Nazwa lub firma", "typ": "osoba"}
        ] if "Nazwa lub firma" in chunk else []
    )

    result = anonimizuj([text], [], model)

    assert result.strony == [text]
    assert result.bramka_ok
    assert result.raport["odrzucone_niezgodne_z_typem"] == 1


def test_w2_wartosc_pola_z_tokenami_zamiany_nie_jest_osoba():
    text = (
        "1.Nazwisko / Nazwa [OSOBA 1] firma            [FIRMA 4]\n"
        "       2.Imiona                                [OSOBA 2]\n"
    )

    assert osoby.wykryj(text) == []


def test_w3_puste_pola_formularza_nie_biora_naglowka_kolumny():
    text = "       Imię                                         NIP\n       Nazwisko                                     REGON\n"
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.strony == [text]
    assert result.bramka_ok
    assert osoby.wykryj(text) == []


def test_k1_wartosc_osoby_w_polu_nazwiska_nadal_jest_zamieniana():
    text = (
        "1.Nazwisko / Nazwa lub firma            ZIELIŃSKI\n"
        "       2.Imiona                                JAN\n"
    )
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.strony == [
        "1.Nazwisko / Nazwa lub firma            [OSOBA 1]\n"
        "       2.Imiona                                [OSOBA 2]\n"
    ]
    assert result.bramka_ok
