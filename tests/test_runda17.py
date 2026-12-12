"""Regresje rundy 17 na zmyślonych przykładach."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys

from anonimizator import anonimizuj
from anonimizator import osoby
from tests.atrapa import AtrapaModelu


ROOT = Path(__file__).resolve().parents[1]


def _anonimizuj(tekst, *, usun=None):
    kwargs = {} if usun is None else {"usun": usun}
    return anonimizuj([tekst], [], AtrapaModelu(lambda *_: []), **kwargs)


def test_osoba_wykrywa_nazwisko_po_imieniu_i_zostawia_adres():
    candidates = osoby.wykryj("Jan Zieliński Lipowa 88E")
    assert any(item["tekst"] == "Jan Zieliński" for item in candidates)
    result = _anonimizuj("Jan Zieliński Lipowa 88E")
    assert result.bramka_ok
    assert result.strony == ["[OSOBA 1] Lipowa 88E"]


def test_osoba_wykrywa_nazwisko_przed_nazwa_stanowiska():
    result = _anonimizuj("Jan Zieliński Prezes Zarządu")
    assert result.bramka_ok
    assert result.strony == ["[OSOBA 1] Prezes Zarządu"]


def test_osoba_wykrywa_odmienione_imie_z_nazwiskiem_i_miasto():
    result = _anonimizuj("Anna Zielińska Warszawa")
    assert result.bramka_ok
    assert result.strony == ["[OSOBA 1] Warszawa"]


def test_nazwisko_dopasowane_po_imieniu_nie_zjada_wyrazow_zdania():
    for text, expected in (
        ("Jan Maria Zieliński Lipowa", "[OSOBA 1] Lipowa"),
        ("Podpisał Jan Zieliński.", "Podpisał [OSOBA 1]."),
        ("Przewodniczący Jan Zieliński otworzył posiedzenie.", "Przewodniczący [OSOBA 1] otworzył posiedzenie."),
        ("Reprezentuje Jan Zieliński, Prezes Zarządu.", "Reprezentuje [OSOBA 1], Prezes Zarządu."),
    ):
        result = _anonimizuj(text)
        assert result.bramka_ok
        assert result.strony == [expected]


def test_usun_z_listy_zastępuje_firme_i_podaje_liczbe_zamian():
    result = _anonimizuj("SB Grysbet Jan Zieliński — Zestawienie kontraktów;;;", usun=["SB Grysbet"])
    assert result.bramka_ok
    assert result.strony == ["[FIRMA 1] [OSOBA 1] — Zestawienie kontraktów;;;"]
    assert result.raport["usuniete_z_listy"] >= 1
    assert all(change.zrodlo != "usun" or change.typ == "firma" for change in result.zamiany)


def test_usun_z_listy_rozpoznaje_osobe_po_formie_pierwszego_wyrazu():
    result = _anonimizuj("Jan Zieliński", usun=["Jan Zieliński"])
    assert result.bramka_ok
    assert result.strony == ["[OSOBA 1]"]
    assert any(change.zrodlo == "usun" and change.typ == "osoba" for change in result.zamiany)


def test_firma_z_poczatku_wiersza_przed_osoba_jest_marka():
    result = _anonimizuj('"GRYSBET" Jan Zieliński Lipowa 88E')
    assert result.bramka_ok
    assert re.fullmatch(r"\[FIRMA \d+\] \[OSOBA \d+\] Lipowa 88E", result.strony[0])


def test_firma_z_poczatku_wiersza_przed_osoba_zostawia_reszte():
    result = _anonimizuj("SB Grysbet Jan Zieliński — Zestawienie kontraktów;;;")
    assert result.bramka_ok
    assert result.strony == ["[FIRMA 1] [OSOBA 1] — Zestawienie kontraktów;;;"]


def test_dluzsza_marka_z_poczatku_wiersza_przed_osoba():
    result = _anonimizuj("Dom Wczasowy Grysbet Anna Zielińska Lipowa 44")
    assert result.bramka_ok
    assert re.fullmatch(r"\[FIRMA \d+\] \[OSOBA \d+\] Lipowa 44", result.strony[0])


def test_nazwy_firmy_moga_zaczynac_sie_mala_litera_z_wielka_w_srodku():
    result = _anonimizuj("D008;grysBET Sp. z o.o.;1110002213")
    assert result.bramka_ok
    assert result.strony == ["D008;[FIRMA 1];[NIP]"]


def test_tabela_z_naglowkiem_imie_nazwisko_anonimizuje_nieznane_imie():
    text = "Lp.\tNazwisko\tImię\tFunkcja\n6\tZieliński\tGerwazy\tProkurent"
    result = _anonimizuj(text)
    assert result.bramka_ok
    assert re.fullmatch(
        r"Lp\.\tNazwisko\tImię\tFunkcja\n6\t\[OSOBA \d+\]\t\[OSOBA \d+\]\tProkurent",
        result.strony[0],
    )


def test_cli_przyjmuje_wielokrotne_usun_i_anonimizuje_plik_txt(tmp_path):
    source = tmp_path / "wejscie.txt"
    source.write_text("SB Grysbet Jan Zieliński — Zestawienie kontraktów;;;", encoding="utf-8")
    output = tmp_path / "wynik"
    empty_model = tmp_path / "atrapa.json"
    empty_model.write_text("[]\n", encoding="utf-8")
    env = dict(os.environ)
    env["ANONIMIZATOR_ATRAPA"] = str(empty_model)
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    completed = subprocess.run(
        [
            sys.executable, str(ROOT / "anonimizuj.py"), str(source), "--wyjscie", str(output),
            "--usun", "SB Grysbet", "--usun", "GRYSBET",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert "Grysbet" not in (output / "strony.txt").read_text(encoding="utf-8")
    report = json.loads((output / "raport.json").read_text(encoding="utf-8"))
    assert report["usuniete_z_listy"] >= 1
