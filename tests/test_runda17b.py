"""Runda 17b: wycieki samych reguł na 40 nowych prawdziwych dokumentach (12.12.2026), odtworzone na zmyślonych danych."""

from anonimizator import anonimizuj
from tests.atrapa import AtrapaModelu


def _a(tekst):
    result = anonimizuj([tekst], [], AtrapaModelu(lambda *_: []))
    assert result.bramka_ok
    return result.strony[0]


def test_krs_z_prefiksem_0001_bez_etykiety():
    # Numery KRS nowszych spółek zaczynają się od 0001; reguła uznawała tylko 0000.
    assert _a("GRYSBET Sp. z o.o. 0001234567 1110002213") == "[FIRMA 1] [KRS] [NIP]"
    assert _a("Numer KRS: 0001234567") == "Numer KRS: [KRS]"
    assert _a("Krajowego Rejestru Sądowego pod numerem 0001234567, NIP") == "Krajowego Rejestru Sądowego pod numerem [KRS], NIP"


def test_kod_pocztowy_z_miekkim_lacznikiem_i_adres_w_ukladzie_krs():
    assert _a("siedziba: ul. Lipowa, nr 38, 61­807 Grysbetowo.") == "siedziba: [ADRES]."


def test_numer_dokumentu_z_grupa_litera_cyfra():
    assert _a("o numerze U1/0002086527/2095 z dnia 2095-01-19") == "o numerze [NUMER] z dnia 2095-01-19"


def test_kontrole_bez_zmian():
    for tekst in ("ISO/IEC 27001", "PN-EN 1090-2", "COVID-19", "data 2095-08-01", "kwota 0001234567,00 zł"):
        assert _a(tekst) == tekst
