"""Regresje rundy 8 na przykładach z kontraktu."""

from anonimizator import anonimizuj
from anonimizator import bramka, firmy
from tests.atrapa import AtrapaModelu


def test_w1_etykiety_przed_nazwa_firmy_sa_pomijane_w_trybie_zwyklym_i_raw():
    text = (
        "Nazwa Faktoranta GRYSBET SP. Z O.O. oraz Nazwa Banku: ____; "
        "Faktora VELOMAR S.A. reprezentuje Prezes."
    )
    expected = (
        "Nazwa Faktoranta [FIRMA 1] oraz Nazwa Banku: ____; "
        "Faktora [FIRMA 2] reprezentuje Prezes."
    )

    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []), naprawy=0)
    assert result.bramka_ok
    assert result.strony == [expected]

    assert [item["tekst"] for item in firmy.wykryj(text)] == [
        "GRYSBET SP. Z O.O.", "VELOMAR S.A.",
    ]
    assert [item["tekst"] for item in firmy.wykryj(text, raw=True)] == [
        "GRYSBET SP. Z O.O.", "VELOMAR S.A.",
    ]


def test_w2_rdzen_firmy_nie_zamienia_terminu_umownego():
    text = "Dane Klienta GRYSBET oraz obowiązki Klienta i prawa Klientów."
    result = anonimizuj(
        [text], [],
        AtrapaModelu(lambda chunk, _keep, _pass: [
            {"tekst": "Klienta GRYSBET", "typ": "firma"}
        ] if "Klienta GRYSBET" in chunk else []),
        naprawy=0,
    )

    assert result.bramka_ok
    assert result.strony == [
        "Dane [FIRMA 1] oraz obowiązki Klienta i prawa Klientów."
    ]


def test_w3_pojedyncze_wyrazy_osoby_i_rdzenie_bramki_pomijaja_terminy():
    text = (
        "Na podstawie Umowy Faktoringowej strony ustalają, że Umowa wchodzi "
        "w życie, a umową objęte są faktury."
    )
    result = anonimizuj(
        [text], [],
        AtrapaModelu(lambda chunk, _keep, _pass: [
            {"tekst": "Umowy Faktoringowej", "typ": "osoba"}
        ] if "Umowy Faktoringowej" in chunk else []),
        naprawy=0,
    )

    assert result.bramka_ok
    assert result.strony == [
        "Na podstawie [OSOBA 1] strony ustalają, że Umowa wchodzi w życie, "
        "a umową objęte są faktury."
    ]
    assert bramka.powody_rdzeni(["Umowa umową"], ["Umowy"]) == []


def test_w4_fragment_osoby_bez_liter_jest_odrzucony_i_nie_blokuje_bramki():
    text = "Operator wskazuje osoby: Imię nazwisko: ______________________ adres e-mail: ____"
    result = anonimizuj(
        [text], [],
        AtrapaModelu(lambda chunk, _keep, _pass: [
            {"tekst": "______________________", "typ": "osoba"}
        ] if "______________________" in chunk else []),
        naprawy=0,
    )

    assert result.bramka_ok
    assert result.strony == [text]
    assert result.raport["odrzucone_niezgodne_z_typem"] == 1


def test_w5_wynik_modelu_z_tokenem_i_domena_nie_blokuje_bramki():
    text = "Strona www: grysbet.pl; odbiorca GRYSBET S.A."
    result = anonimizuj(
        [text], [],
        AtrapaModelu(lambda _chunk, _keep, przejscie: (
            [{"tekst": "[FIRMA 1].pl", "typ": "adres"}]
            if przejscie == "bramka" else []
        )),
        naprawy=0,
    )

    assert result.bramka_ok
    assert result.strony == ["Strona www: [FIRMA 1].pl; odbiorca [FIRMA 1]"]
    assert bramka.powody_znalezisk([
        {"tekst": "[FIRMA 2].pl", "typ": "adres", "strona": 1}
    ]) == []
    assert bramka.powody_znalezisk([
        {"tekst": "www.[FIRMA 2].pl", "typ": "adres", "strona": 1}
    ]) == []
    assert bramka.powody_znalezisk([
        {"tekst": "[FIRMA 1] Anna Zielińska", "typ": "osoba", "strona": 1}
    ])


def test_bramka_rdzeni_sprawdza_dopasowania_po_terminie():
    # Odbiór rundy 8: pierwsze dopasowanie rdzenia jest terminem umownym, drugie to pozostałe nazwisko.
    powody = bramka.powody_rdzeni(["Umowa zawarta; podpisał Umowski."], ["Umowski"])
    assert powody == ["rdzen, strona 1"]
