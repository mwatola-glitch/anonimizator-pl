"""Regresje rundy 18 na fikcyjnych przykładach z kontraktu."""

import pytest

from anonimizator import anonimizuj
from tests.atrapa import AtrapaModelu


def _run(pages, model_candidates=(), usun=None):
    def choose(chunk, _keep, _pass):
        return [item for item in model_candidates if item["tekst"] in chunk]

    return anonimizuj(pages, [], AtrapaModelu(choose), naprawy=0, usun=usun)


@pytest.mark.parametrize("text", [
    "Pełnomocnik Powoda: Do uzupełnienia.\nNa koszt powoda, z obciążeniem pozwanych.",
    "TRANSAKCJE W INNEJ WALUCIE\nTransakcje zrealizowane w innej walucie niż PLN.",
    "Wpis do Krajowego Rejestru Długów Biura Informacji Gospodarczej S.A. oraz do Krajowego Rejestru Sądowego.",
    "Rachunek w Kaszubski Bank Spółdzielczy oraz w Banku Grysbet S.A.",
    "BNP Paribas Faktoring Sp. z o.o. oraz NFG S.A.",
    "zgodnie z ust. 2 umowy",
    "opisane w Załączniku nr 1.",
    "Strona: www.grysbet.pl",
    "Inwestor: Gmina Grysbetowo",
    "Zaległości: Nie",
    "AKT NOTARIALNY, NOTARIUSZ",
])
def test_tekst_nie_jest_osoba_instytucja_adresem_ani_jednowyrazowym_aliasem(text):
    result = _run([text])
    assert result.bramka_ok
    assert result.strony == [text]


def test_osoba_z_fragmentu_modelu_odpada_gdy_wyraz_jest_malymi_literami_na_innej_stronie():
    pages = ["Jan Zieliński podpisał.", "Kontakt: zieliński"]
    result = _run(pages, [{"tekst": "Jan Zieliński", "typ": "osoba"}])
    assert result.bramka_ok
    assert result.strony == pages


def test_wpisane_w_usun_nadal_jest_zamieniane_mimo_malej_formy_w_dokumencie():
    text = "Jan Zieliński podpisał. Później napisano zieliński."
    result = _run([text], usun=["Jan Zieliński"])
    assert result.bramka_ok
    assert result.strony == ["[OSOBA 1] podpisał. Później napisano [OSOBA 1]."]


def test_adres_www_jako_mala_czesc_nazwy_osoby_nie_odrzuca_osoby():
    text = "Jan Zieliński podpisał.\nKontakt: jan.zielinski@grysbet.pl"
    result = _run([text])
    assert result.bramka_ok
    assert result.strony == ["[OSOBA 1] podpisał.\nKontakt: [EMAIL]"]


def test_faktorone_zostaje_a_grysbet_z_forma_prawna_jest_zamieniany():
    text = "Umowa faktoringu z FaktorOne S.A. dla GRYSBET Sp. z o.o."
    result = _run([text])
    assert result.bramka_ok
    assert result.strony == ["Umowa faktoringu z FaktorOne S.A. dla [FIRMA 1]"]


def test_zielona_z_forma_prawna_jest_zamieniana_bez_zmiany_malego_przymiotnika():
    text = "Zielona Sp. z o.o. dostarcza towar. Trawa jest zielona."
    result = _run([text])
    assert result.bramka_ok
    assert result.strony == ["[FIRMA 1] dostarcza towar. Trawa jest zielona."]


@pytest.mark.parametrize("text", ["ust. 2", "Załączniku nr 1"])
def test_fragment_modelu_adres_odpada_gdy_zawiera_tylko_elementy_nienazwowe(text):
    source = f"opis {text}."
    result = _run([source], [{"tekst": text, "typ": "adres"}])
    assert result.bramka_ok
    assert result.strony == [source]


def test_www_z_modelu_nie_jest_adresem_do_zamiany():
    text = "Strona: www.grysbet.pl"
    result = _run([text], [{"tekst": "www", "typ": "adres"}])
    assert result.bramka_ok
    assert result.strony == [text]


def test_firma_gminna_z_modelu_odpada():
    text = "Inwestor: Gmina Grysbetowo"
    result = _run([text], [{"tekst": "Gmina Grysbetowo", "typ": "firma"}])
    assert result.bramka_ok
    assert result.strony == [text]


def test_osoba_jan_zielinski_nadal_jest_zamieniana():
    text = "Pełnomocnik: Jan Zieliński."
    result = _run([text])
    assert result.bramka_ok
    assert result.strony == ["Pełnomocnik: [OSOBA 1]."]


@pytest.mark.parametrize(("text", "fragment"), [
    ("Zaległości: Nie", "Nie"),
    ("AKT NOTARIALNY, NOTARIUSZ", "NOTARIUSZ"),
])
def test_slowo_z_zamknietej_listy_z_modelu_nie_jest_osoba(text, fragment):
    result = _run([text], [{"tekst": fragment, "typ": "osoba"}])
    assert result.bramka_ok
    assert result.strony == [text]


@pytest.mark.parametrize("text", [
    "ANALIZA WIARYGODNOŚCI PŁATNICZEJ KRD BIG S.A.\nPodmiot jest dopisany do bazy KRD BIG S.A. TAK",
    "Raport z BIK oraz ERIF BIG S.A.",
])
def test_biura_informacji_gospodarczej_zostaja_bez_zatrzymania_bramki(text):
    result = _run([text])
    assert result.bramka_ok
    assert result.strony == [text]



def test_bramka_firm_nie_zatrzymuje_na_wystapieniu_malymi_literami():
    from anonimizator import bramka

    kandydaci = [{"tekst": "PODSTAWA ZOBOWIĄZANIA GRYSBET S.A."}]
    assert bramka.powody_firm_raw(["Limit wyznaczony na podstawie danych."], kandydaci) == []
    assert bramka.powody_firm_raw(["Limit wyznaczony na Podstawie danych."], kandydaci) == ["firma -raw, strona 1"]


def test_instytucja_z_ukladu_strony_nie_zatrzymuje_bramki():
    text = "Wierzyciel: Krajowy Rejestr Długów Biuro Informacji Gospodarczej S.A.\nRachunek: Bank Grysbet S.A."
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []), naprawy=0, strony_raw=[text])
    assert result.bramka_ok, result.raport["bramka"]
    assert result.strony == [text]


def test_adres_email_zlamany_po_malpie_nie_odrzuca_osoby():
    text = "Z poważaniem\nJan Zieliński\ne-mail: jan.zielinski@\ngrysbet.pl"
    result = _run([text])
    assert result.bramka_ok
    assert "Zieliński" not in result.strony[0]
    assert result.strony[0].startswith("Z poważaniem\n[OSOBA 1]\n")
