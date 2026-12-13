"""Runda 19: reszta szkód po rundzie 18b (pomiar 13.12.2026 na 40 prawdziwych dokumentach), na zmyślonych danych."""

import pytest

from anonimizator import anonimizuj
from tests.atrapa import AtrapaModelu


def _pusty():
    return AtrapaModelu(lambda *_: [])


def _bramka(fragmenty):
    def wybierz(chunk, _keep, przejscie):
        if przejscie == "wykrycie":
            return []
        return [item for item in fragmenty if item["tekst"] in chunk]

    return AtrapaModelu(wybierz)


@pytest.mark.parametrize("text", [
    "DATA WYMAGALNOŚCI          KWOTA",
    "EU Terrorists List; Israel Terrorists List",
])
def test_naglowki_nie_sa_osoba(text):
    result = anonimizuj([text], [], _pusty())
    assert result.bramka_ok
    assert result.strony == [text]


@pytest.mark.parametrize(("text", "fragment", "typ"), [
    ("Wskaźnik odgrywa kluczową rolę.\nJan Zieliński podpisał.", "rolę", "osoba"),
    ("Nie wiadomo, jaki jest termin.\nJan Zieliński podpisał.", "jaki", "osoba"),
    ("Plik ma podpis sig.\nJan Zieliński podpisał.", "sig", "firma"),
])
def test_wskazanie_z_bramki_przechodzi_kontrole(text, fragment, typ):
    result = anonimizuj([text], [], _bramka([{"tekst": fragment, "typ": typ}]))
    assert result.bramka_ok
    assert result.strony == [text.replace("Jan Zieliński", "[OSOBA 1]")]


def test_urzad_w_srodku_nazwy_nie_jest_firma():
    text = "Inwestor: Pomorski Urząd Wojewódzki w Grysbetowie"

    def wybierz(chunk, _keep, przejscie):
        return [{"tekst": "Pomorski Urząd Wojewódzki w Grysbetowie", "typ": "firma"}] if przejscie == "wykrycie" else []

    result = anonimizuj([text], [], AtrapaModelu(wybierz))
    assert result.bramka_ok
    assert result.strony == [text]


def test_adres_www_wskazany_przez_bramke_nie_zatrzymuje():
    text = "GRYSBET Sp. z o.o. publikuje na www.GRYSBET.Wydawnictwo.pl"
    result = anonimizuj([text], [], _bramka([{"tekst": "www.[FIRMA 1].Wydawnictwo.pl", "typ": "adres"}]))
    assert result.bramka_ok
    assert result.strony == ["[FIRMA 1] publikuje na www.[FIRMA 1].Wydawnictwo.pl"]


def test_kontrola_prawdziwa_osoba_wskazana_przez_bramke_nadal_zamieniana():
    text = "Umowę podpisał Gerwazy Zieliński."
    result = anonimizuj([text], [], _bramka([{"tekst": "Gerwazy Zieliński", "typ": "osoba"}]))
    assert result.bramka_ok
    assert "Zieliński" not in result.strony[0]


def test_wystapienie_malymi_literami_nie_jest_zamieniane_przez_odmiane():
    # Osoba wersalikami (odpis KRS) dawała wzorzec nazwiska z odmianą, który trafiał w „na jaki została utworzona”.
    from anonimizator.zamiana import zamien_strony

    text = "PREZES: JAN JAKI\nCzas, na jaki została utworzona spółka, w jakiej formie."
    output, _ = zamien_strony([text], [{"tekst": "JAN JAKI", "typ": "osoba", "zrodlo": "osoby"}])
    assert output == ["PREZES: [OSOBA 1]\nCzas, na jaki została utworzona spółka, w jakiej formie."]


def test_alias_firmy_nie_zamienia_wyrazu_malymi_literami():
    from anonimizator.zamiana import zamien_strony

    text = "SIG Sp. z o.o. przesłała plik z podpisem sig."
    output, _ = zamien_strony([text], [{"tekst": "SIG Sp. z o.o.", "typ": "firma", "zrodlo": "firmy"}])
    assert output == ["[FIRMA 1] przesłała plik z podpisem sig."]
