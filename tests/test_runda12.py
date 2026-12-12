"""Regresje rundy 12 na przykładach z kontraktu."""

from anonimizator import anonimizuj
from anonimizator.chronione import zakresy_chronione
from anonimizator.firmy import wzorzec_zamiany
from tests.atrapa import AtrapaModelu


def test_w1a_slowodaty_bez_r_i_czas_sa_chronione_przed_fragmentem_modelu():
    text = "Data: 9 grudnia 2095, 16:41 Temat: oferta"
    assert any(value == "9 grudnia 2095" for _, _, value in zakresy_chronione(text))

    result = anonimizuj(
        [text], [], AtrapaModelu(lambda chunk, *_: [
            {"tekst": "9 grudnia 2095, 16:41", "typ": "adres"}
            if "9 grudnia 2095, 16:41" in chunk else {}
        ] if "9 grudnia 2095, 16:41" in chunk else []),
    )

    assert result.bramka_ok
    assert result.strony == [text]
    assert result.raport["odrzucone_chronione"] >= 1


def test_w1b_rok_z_r_jest_chroniony_przed_fragmentem_modelu():
    text = "Wnioskodawca wykazał za 2095 r. przychody w wysokości 14 260 000 zł."
    assert any(value == "2095 r." for _, _, value in zakresy_chronione(text))
    assert any(
        value == "2095 roku"
        for _, _, value in zakresy_chronione(text.replace("2095 r.", "2095 roku"))
    )

    result = anonimizuj(
        [text], [], AtrapaModelu(lambda chunk, *_: [
            {"tekst": "2095 r.", "typ": "adres"}
        ] if "2095 r." in chunk else []),
    )

    assert result.bramka_ok
    assert result.strony == [text]
    assert result.raport["odrzucone_chronione"] >= 1


def test_w2a_fragment_modelu_zaczynajacy_sie_od_sadu_jest_odrzucony():
    text = (
        "Sąd prowadzący rejestr: Sąd Rejonowy Grysbetowo-Wschód w Grysbetowie, "
        "VIII Wydział Gospodarczy Krajowego Rejestru Sądowego"
    )
    fragment = "Sąd Rejonowy Grysbetowo-Wschód w Grysbetowie, VIII Wydział Gospodarczy Krajowego Rejestru Sądowego"
    result = anonimizuj(
        [text], [], AtrapaModelu(lambda chunk, *_: [
            {"tekst": fragment, "typ": "adres"}
        ] if fragment in chunk else []),
    )

    assert result.bramka_ok
    assert result.strony == [text]
    assert result.raport["odrzucone_niezgodne_z_typem"] == 1


def test_w2b_fragmenty_modelu_sadu_i_rejestru_sa_odrzucone():
    text = (
        "skierowaniem sprawy do Sądu Rejonowego Grysbetowo-Północ w Grysbetowie "
        "oraz zgłoszeniem do Krajowego Rejestru Długów."
    )
    court = "Sądu Rejonowego Grysbetowo-Północ w Grysbetowie"
    registry = "Krajowego Rejestru Długów"
    fragments = [
        {"tekst": court, "typ": "adres"},
        {"tekst": registry, "typ": "firma"},
    ]
    result = anonimizuj(
        [text], [], AtrapaModelu(lambda chunk, *_: [
            item for item in fragments if item["tekst"] in chunk
        ]),
    )

    assert result.bramka_ok
    assert result.strony == [text]
    assert result.raport["odrzucone_niezgodne_z_typem"] == 2


def test_w3_fragmenty_modelu_paragrafu_sa_odrzucone():
    text = "prześlemy formalnie zgodnie z § 3 Umowy oraz $ 4 ust. 2 OWU."
    fragments = [
        {"tekst": "§ 3 Umowy", "typ": "adres"},
        {"tekst": "$ 4 ust. 2 OWU", "typ": "adres"},
    ]
    result = anonimizuj(
        [text], [], AtrapaModelu(lambda chunk, *_: [
            item for item in fragments if item["tekst"] in chunk
        ]),
    )

    assert result.bramka_ok
    assert result.strony == [text]
    assert result.raport["odrzucone_niezgodne_z_typem"] == 2


def test_w4_nazwisko_po_roli_jest_osoba_takze_w_odmianie():
    text = (
        "Pozwany: Tartaki Zieliński Sp. k. Uwaga: wspólnik Zieliński odpowiada "
        "subsydiarnie, a komplementariusza Zielińskiego wezwano."
    )
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == [
        "Pozwany: [FIRMA 1] Uwaga: wspólnik [OSOBA 1] odpowiada subsydiarnie, "
        "a komplementariusza [OSOBA 1] wezwano."
    ]


def test_w4k_slowa_poza_roznaniem_osob_po_roli_zostaja():
    text = "Prezes Zarządu podpisuje, a pełnomocnik Spółki przekazuje Faktorowi dokumenty."
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == [text]


def test_w5_lacznik_firmy_dopuszcza_spacje_i_przelamanie_wiersza():
    text = (
        "Klient: GRYSBET-PLAST Sp. z o.o. W siedzibie spółki GRYSBET- PLAST "
        "oraz GRYSBET-\nPLAST odbyła się kontrola."
    )
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == [
        "Klient: [FIRMA 1] W siedzibie spółki [FIRMA 1] oraz [FIRMA 1] odbyła się kontrola."
    ]
    for form in ("GRYSBET-PLAST", "GRYSBET- PLAST", "GRYSBET-\nPLAST"):
        assert wzorzec_zamiany("GRYSBET-PLAST").search(form)
