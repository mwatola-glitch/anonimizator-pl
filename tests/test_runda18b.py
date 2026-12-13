"""Runda 18b: kawałki z pętli napraw przechodzą tę samą kontrolę co fragmenty modelu (pomiar 13.12.2026: „pdf” 28 razy jako adres)."""

from anonimizator import anonimizuj
from tests.atrapa import AtrapaModelu


def _model_jednorazowy(fragment, typ):
    stan = {"bramka": 0}

    def wybierz(chunk, _keep, przejscie):
        if przejscie == "wykrycie":
            return []
        stan["bramka"] += 1
        return [{"tekst": fragment, "typ": typ}] if stan["bramka"] == 1 and fragment in chunk else []

    return AtrapaModelu(wybierz)


def test_kawalek_malymi_literami_z_naprawy_nie_jest_adresem():
    text = "Załącznik nr 1 dla Jan Zieliński.pdf\nPlik zapisano jako pdf."
    result = anonimizuj([text], [], _model_jednorazowy("dla [OSOBA 1].pdf", "adres"))
    assert result.bramka_ok
    assert result.strony == ["Załącznik nr 1 dla [OSOBA 1].pdf\nPlik zapisano jako pdf."]


def test_kawalek_bez_cyfry_i_ulicy_z_naprawy_nie_jest_adresem():
    text = "Załącznik nr 2 dla Jan Zieliński Wezwanie Zbiorcze\nWezwanie Zbiorcze wysłano."
    result = anonimizuj([text], [], _model_jednorazowy("[OSOBA 1] Wezwanie Zbiorcze", "adres"))
    assert result.bramka_ok
    assert result.strony == ["Załącznik nr 2 dla [OSOBA 1] Wezwanie Zbiorcze\nWezwanie Zbiorcze wysłano."]


def test_kontrola_prawdziwy_adres_z_naprawy_nadal_zamieniany():
    text = "Jan Zieliński, ul. Lipowa 7, Grysbetowo"
    result = anonimizuj([text], [], _model_jednorazowy("[OSOBA 1], ul. Lipowa 7", "adres"))
    assert result.bramka_ok
    assert "Lipowa" not in result.strony[0]


def test_instytucja_jako_termin_umowny_nie_jest_firma():
    text = "Instytucja wypłaca środki. Klient zwraca je Instytucji, a spór z Instytucją rozstrzyga sąd."

    def wybierz(chunk, _keep, przejscie):
        return [{"tekst": "Instytucji", "typ": "firma"}] if "Instytucji" in chunk else []

    result = anonimizuj([text], [], AtrapaModelu(wybierz))
    assert result.bramka_ok
    assert result.strony == [text]
