"""Regresje rundy 9 na przykładach z kontraktu."""

from anonimizator import anonimizuj
from anonimizator import bramka
from tests.atrapa import AtrapaModelu


def test_w1a_fragment_adresu_ma_granice_wyrazow():
    text = "Lokal XY 5, budynek XY 51, XY 5A"
    result = anonimizuj(
        [text], [],
        AtrapaModelu(lambda *_: [{"tekst": "XY 5", "typ": "adres"}]),
    )

    assert result.bramka_ok
    assert result.strony == ["Lokal [ADRES], budynek XY 51, XY 5A"]


def test_w1b_fragmentu_numeru_nie_zamienia_dat_na_innej_stronie():
    pages = ["Umowa nr 2095 obowiązuje.", "Zawarta dnia 19.09.2095 r."]
    result = anonimizuj(
        pages, [],
        AtrapaModelu(lambda *_: [{"tekst": "2095", "typ": "numer"}]),
    )

    assert result.bramka_ok
    assert result.strony == ["Umowa nr [NUMER] obowiązuje.", "Zawarta dnia 19.09.2095 r."]


def test_w1c_kwota_pozostaje_bez_zmian():
    text = "Wartość umowy: 1 110 001 107,00 zł netto."
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []))

    assert result.bramka_ok
    assert result.strony == [text]


def test_w2_krotkie_fragmenty_modelu_sa_odrzucone_zgodnie_z_typem():
    text = "Zgodnie z § 5 ust. 2 oraz przypisem [3]: 1. Pozycja [U] lok. R"
    fragments = ["[3]", "1.", "§ 5", "ust. 2", "R", "[U]"]
    result = anonimizuj(
        [text], [],
        AtrapaModelu(lambda chunk, *_: [
            {"tekst": fragment, "typ": typ}
            for fragment, typ in zip(fragments, ["numer"] * 4 + ["adres", "osoba"])
            if fragment in chunk
        ]),
    )

    assert result.bramka_ok
    assert result.strony == [text]
    assert result.raport["odrzucone_niezgodne_z_typem"] == 6


def test_w2k_numer_umowy_z_cyfrowymi_separatorami_zostaje_zamieniony():
    result = anonimizuj(
        ["Umowa UM/2095/123 obowiązuje."], [],
        AtrapaModelu(lambda chunk, *_: [
            {"tekst": "UM/2095/123", "typ": "numer"}
        ] if "UM/2095/123" in chunk else []),
    )

    assert result.bramka_ok
    assert result.strony == ["Umowa [NUMER] obowiązuje."]


def test_w3_przypisy_i_formy_prawne_nie_blokuja_wskazan():
    clean = ["[ADRES] [2]", "[NUMER] [1]", "[FIRMA 2] SPÓŁKA Z", "[FIRMA 5] S.A"]
    for text in clean:
        assert bramka.powody_znalezisk([{"tekst": text, "typ": "firma", "strona": 1}]) == []

    for text in ("[FIRMA 1] Anna Zielińska", "[FIRMA 1] GRYSBET"):
        assert bramka.powody_znalezisk([{"tekst": text, "typ": "firma", "strona": 1}])


def test_w4_wskazanie_z_tokenem_naprawia_email_z_czesci_lokalnej():
    text = "GRYSBET S.A. Kontakt: a.zielinska@grysbet-\nholding.example w sprawie umowy."

    def fragments(_chunk, _keep, passage):
        if passage == "bramka":
            return [{"tekst": "a.zielinska@[FIRMA 1]-", "typ": "email"}]
        return []

    result = anonimizuj([text], [], AtrapaModelu(fragments))

    assert result.bramka_ok
    assert result.strony == ["[FIRMA 1] Kontakt: [EMAIL][FIRMA 1]-\nholding.example w sprawie umowy."]
    assert result.raport["naprawy"] == 1
