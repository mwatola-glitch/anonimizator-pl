import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]


def _slad(*wpisy):
    return [dict(oryginal=oryginal, zamiennik=token) for oryginal, token in wpisy]


class AtrapaOdmiany:
    def __init__(self, formy):
        self.formy = iter(formy)
        self.wywolania = []

    def forma(self, zdanie, nazwa):
        self.wywolania.append((zdanie, nazwa))
        return next(self.formy)


def test_osoba_wybiera_najkrotsza_forme_a_firma_pierwszego_wpisu():
    from anonimizator.przywracanie import przywroc

    wynik = przywroc(
        "[OSOBA 1] reprezentuje [FIRMA 1].",
        _slad(
            ("Jan Kowalski", "[OSOBA 1]"),
            ("Jana Kowalskiego", "[OSOBA 1]"),
            ("Firma Testowa sp. z o.o.", "[FIRMA 1]"),
        ),
    )
    assert wynik.tekst == "Jan Kowalski reprezentuje Firma Testowa sp. z o.o.."
    assert wynik.tokeny == ["[OSOBA 1]", "[FIRMA 1]"]
    assert wynik.wystapienia == 2
    assert wynik.niejednoznaczne == []
    assert wynik.nieznane == []


def test_osoba_wybiera_najkrotsza_forme_z_imieniem_z_listy():
    from anonimizator.przywracanie import przywroc

    wynik = przywroc(
        "Podpis: [OSOBA 1].",
        _slad(
            ("Annę Zielińską", "[OSOBA 1]"),
            ("Anna Zielińska", "[OSOBA 1]"),
            ("Anny Zielińskiej", "[OSOBA 1]"),
        ),
    )
    assert wynik.tekst == "Podpis: Anna Zielińska."


def test_osoba_najkrotsza_forma_przy_remisie_kandydatow_z_imieniem():
    from anonimizator.przywracanie import przywroc

    wynik = przywroc(
        "[OSOBA 1]",
        _slad(("Jana Kowalskiego", "[OSOBA 1]"), ("Jan Kowalski", "[OSOBA 1]")),
    )
    assert wynik.tekst == "Jan Kowalski"


def test_osoba_bez_imienia_z_listy_uzywa_pierwszego_wpisu():
    from anonimizator.przywracanie import przywroc

    wynik = przywroc(
        "[OSOBA 1]",
        _slad(("Kowalskiego", "[OSOBA 1]"), ("Kowalski", "[OSOBA 1]")),
    )
    assert wynik.tekst == "Kowalskiego"


def test_odmiana_dopasowuje_kazde_wystapienie_do_zdania():
    from anonimizator.przywracanie import przywroc

    odmiana = AtrapaOdmiany(["Tomasz Kęsicki", "Anny Zielińskiej"])
    tekst = "[OSOBA 2] przekazuje dokumenty. Korespondencję do [OSOBA 1] kierować na adres."
    slad = _slad(
        ("Tomasz Kęsicki", "[OSOBA 2]"),
        ("Anna Zielińska", "[OSOBA 1]"),
    )
    wynik = przywroc(tekst, slad, odmiana=odmiana)

    assert wynik.tekst == "Tomasz Kęsicki przekazuje dokumenty. Korespondencję do Anny Zielińskiej kierować na adres."
    assert odmiana.wywolania == [
        ("⟦X⟧ przekazuje dokumenty.", "Tomasz Kęsicki"),
        ("Korespondencję do ⟦X⟧ kierować na adres.", "Anna Zielińska"),
    ]
    assert wynik.odmiana == {"zapytania": 2, "zmienione": 1, "odrzucone": 0}


def test_odmiana_kontekstu_uwzglednia_inne_przywrocone_tokeny():
    from anonimizator.przywracanie import przywroc

    odmiana = AtrapaOdmiany(["Tomasz Kęsicki", "Anna Zielińska"])
    wynik = przywroc(
        "[OSOBA 2] przekazuje [OSOBA 1] dokumenty.",
        _slad(("Tomasz Kęsicki", "[OSOBA 2]"), ("Anna Zielińska", "[OSOBA 1]")),
        odmiana=odmiana,
    )

    assert odmiana.wywolania[1] == ("Tomasz Kęsicki przekazuje ⟦X⟧ dokumenty.", "Anna Zielińska")
    assert wynik.tekst == "Tomasz Kęsicki przekazuje Anna Zielińska dokumenty."


def test_odmiana_odrzuca_formy_niezgodne_z_rdzeniami_liczba_slow_lub_tokenami():
    from anonimizator.przywracanie import przywroc

    odmiana = AtrapaOdmiany(["Anny Kowalskiej", "Anny", "[OSOBA 1]"])
    wynik = przywroc(
        "[OSOBA 1]. [OSOBA 1]. [OSOBA 1].",
        _slad(("Anna Zielińska", "[OSOBA 1]")),
        odmiana=odmiana,
    )

    assert wynik.tekst == "Anna Zielińska. Anna Zielińska. Anna Zielińska."
    assert wynik.odmiana == {"zapytania": 3, "zmienione": 0, "odrzucone": 3}


def test_odmiana_nie_wywoluje_modelu_dla_firmy_ani_tokenu_wspolnego():
    from anonimizator.przywracanie import przywroc

    odmiana = AtrapaOdmiany(["Anna Zielińska"])
    wynik = przywroc(
        "[FIRMA 1] i [NIP] oraz [OSOBA 1].",
        _slad(("Firma Testowa sp. z o.o.", "[FIRMA 1]"), ("Anna Zielińska", "[OSOBA 1]")),
        odmiana=odmiana,
    )

    assert wynik.tekst == "Firma Testowa sp. z o.o. i [NIP] oraz Anna Zielińska."
    assert odmiana.wywolania == [("Firma Testowa sp. z o.o. i [NIP] oraz ⟦X⟧.", "Anna Zielińska")]


def test_cli_odmiana_atrapa_raportuje_liczniki_bez_form_osoby(tmp_path):
    odpowiedz = tmp_path / "odpowiedz.txt"
    slad = tmp_path / "slad.json"
    formy = tmp_path / "formy.json"
    wyjscie = tmp_path / "wynik.txt"
    odpowiedz.write_text("Do [OSOBA 1].", encoding="utf-8")
    slad.write_text(json.dumps(_slad(("Anna Zielińska", "[OSOBA 1]"))), encoding="utf-8")
    formy.write_text(json.dumps([{"nazwa": "Anna Zielińska", "forma": "Anny Zielińskiej"}]), encoding="utf-8")
    env = dict(os.environ, ANONIMIZATOR_ATRAPA_ODMIANY=str(formy), PYTHONPATH=f"{ROOT}:{os.environ.get('PYTHONPATH', '')}")

    run = subprocess.run(
        [sys.executable, str(ROOT / "przywroc.py"), str(odpowiedz), "--slad", str(slad), "--wyjscie", str(wyjscie), "--odmiana"],
        env=env, capture_output=True, text=True,
    )

    assert run.returncode == 0, run.stderr
    assert wyjscie.read_text(encoding="utf-8") == "Do Anny Zielińskiej."
    assert json.loads(run.stdout)["odmiana"] == {"zapytania": 1, "zmienione": 1, "odrzucone": 0}
    assert "Anna Zielińska" not in run.stdout
    assert "Anny Zielińskiej" not in run.stdout


def test_cli_odmiana_blad_ollamy_zwraca_4_i_nie_tworz_wyniku(tmp_path):
    odpowiedz = tmp_path / "odpowiedz.txt"
    slad = tmp_path / "slad.json"
    wyjscie = tmp_path / "wynik.txt"
    odpowiedz.write_text("Do [OSOBA 1].", encoding="utf-8")
    slad.write_text(json.dumps(_slad(("Anna Zielińska", "[OSOBA 1]"))), encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=f"{ROOT}:{os.environ.get('PYTHONPATH', '')}")

    run = subprocess.run(
        [sys.executable, str(ROOT / "przywroc.py"), str(odpowiedz), "--slad", str(slad), "--wyjscie", str(wyjscie), "--odmiana", "--ollama", "http://127.0.0.1:9"],
        env=env, capture_output=True, text=True,
    )

    assert run.returncode == 4
    assert not wyjscie.exists()


def test_nip_jedna_wartosc_jest_przywracany_a_wiele_jest_niejednoznaczne(tmp_path):
    from anonimizator.przywracanie import przywroc

    jedna = przywroc("NIP [NIP] / [NIP]", _slad(("7251801106", "[NIP]"), ("7251801106", "[NIP]")))
    assert jedna.tekst == "NIP 7251801106 / 7251801106"
    assert jedna.wystapienia == 2
    assert jedna.niejednoznaczne == []

    odpowiedz = tmp_path / "odpowiedz.txt"
    slad = tmp_path / "slad.json"
    wyjscie = tmp_path / "wynik.txt"
    odpowiedz.write_text("[NIP]", encoding="utf-8")
    slad.write_text(json.dumps(_slad(("7251801106", "[NIP]"), ("8567346210", "[NIP]"))), encoding="utf-8")
    run = subprocess.run([sys.executable, str(ROOT / "przywroc.py"), str(odpowiedz), "--slad", str(slad), "--wyjscie", str(wyjscie)], capture_output=True, text=True)
    assert run.returncode == 3
    assert wyjscie.read_text(encoding="utf-8") == "[NIP]"
    assert json.loads(run.stdout)["niejednoznaczne"] == ["[NIP]"]


def test_tokeny_o_wspolnym_prefiksie_sa_podmieniane_odrebnie():
    from anonimizator.przywracanie import przywroc

    wynik = przywroc("[OSOBA 10] i [OSOBA 1]", _slad(("Osoba Dziesięć", "[OSOBA 10]"), ("Osoba Jeden", "[OSOBA 1]")))
    assert wynik.tekst == "Osoba Dziesięć i Osoba Jeden"
    assert wynik.tokeny == ["[OSOBA 10]", "[OSOBA 1]"]


def test_nieznane_tokeny_zostaja_i_cli_zwraca_3(tmp_path):
    odpowiedz = tmp_path / "odpowiedz.txt"
    slad = tmp_path / "slad.json"
    wyjscie = tmp_path / "wynik.txt"
    odpowiedz.write_text("[OSOBA 7] [PESEL]", encoding="utf-8")
    slad.write_text("[]", encoding="utf-8")
    run = subprocess.run([sys.executable, str(ROOT / "przywroc.py"), str(odpowiedz), "--slad", str(slad), "--wyjscie", str(wyjscie)], capture_output=True, text=True)
    assert run.returncode == 3
    assert wyjscie.read_text(encoding="utf-8") == "[OSOBA 7] [PESEL]"
    assert json.loads(run.stdout)["nieznane"] == ["[OSOBA 7]", "[PESEL]"]


def test_tekst_bez_tokenow_pozostaje_bez_zmian():
    from anonimizator.przywracanie import przywroc

    tekst = "Linia 1\r\nLinia 2\tbez zmian."
    wynik = przywroc(tekst, [])
    assert wynik.tekst == tekst
    assert wynik.tokeny == []
    assert wynik.wystapienia == 0
    assert wynik.niejednoznaczne == []
    assert wynik.nieznane == []


def test_cli_zapisuje_0600_i_bezpieczny_raport_json(tmp_path):
    odpowiedz = tmp_path / "odpowiedz.txt"
    slad = tmp_path / "slad.json"
    wyjscie = tmp_path / "wynik.txt"
    oryginal = "Jan Kowalski"
    odpowiedz.write_text("[OSOBA 1]", encoding="utf-8")
    slad.write_text(json.dumps(_slad((oryginal, "[OSOBA 1]"))), encoding="utf-8")

    for mode in (0o644, 0o600):
        wyjscie.write_text("stary wynik", encoding="utf-8")
        wyjscie.chmod(mode)
        run = subprocess.run([sys.executable, str(ROOT / "przywroc.py"), str(odpowiedz), "--slad", str(slad), "--wyjscie", str(wyjscie)], capture_output=True, text=True)
        assert run.returncode == 0
        assert wyjscie.stat().st_mode & 0o777 == 0o600
        raport = json.loads(run.stdout)
        assert raport == {"wystapienia": 1, "tokeny": ["[OSOBA 1]"], "niejednoznaczne": [], "nieznane": []}
        assert oryginal not in run.stdout


@pytest.mark.parametrize("brak_pliku", [False, True])
def test_cli_bledne_wejscie_zwraca_2_i_nie_tworz_wyniku(tmp_path, brak_pliku):
    odpowiedz = tmp_path / "odpowiedz.txt"
    slad = tmp_path / "slad.json"
    wyjscie = tmp_path / "wynik.txt"
    if brak_pliku:
        odpowiedz.write_text("tekst", encoding="utf-8")
        slad.write_text("{}", encoding="utf-8")
    else:
        slad.write_text("[]", encoding="utf-8")
    run = subprocess.run([sys.executable, str(ROOT / "przywroc.py"), str(odpowiedz), "--slad", str(slad), "--wyjscie", str(wyjscie)], capture_output=True, text=True)
    assert run.returncode == 2
    assert not wyjscie.exists()


def test_cli_pelna_droga_przez_anonimizator(tmp_path):
    source = tmp_path / "in.txt"
    source.write_text("Umowa z Jan Kowalski, NIP: 7251801106.", encoding="utf-8")
    candidates = tmp_path / "candidates.json"
    candidates.write_text(json.dumps([{"tekst": "Jan Kowalski", "typ": "osoba"}]), encoding="utf-8")
    env = dict(os.environ, ANONIMIZATOR_ATRAPA=str(candidates), PYTHONPATH=f"{ROOT}:{os.environ.get('PYTHONPATH', '')}")
    outdir = tmp_path / "anonimizacja"
    slad = tmp_path / "slad.json"
    anon = subprocess.run([sys.executable, str(ROOT / "anonimizuj.py"), str(source), "--wyjscie", str(outdir), "--slad", str(slad)], env=env, capture_output=True, text=True)
    assert anon.returncode == 0, anon.stderr
    wynik = tmp_path / "przywrocone.txt"
    restore = subprocess.run([sys.executable, str(ROOT / "przywroc.py"), str(outdir / "strony.txt"), "--slad", str(slad), "--wyjscie", str(wynik)], env=env, capture_output=True, text=True)
    assert restore.returncode == 0, restore.stderr
    assert wynik.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")
