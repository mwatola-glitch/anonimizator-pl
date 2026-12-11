"""Regresje rundy 7 na fikcyjnych plikach Office."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

from anonimizator.model import BladModelu, OllamaKlient


ROOT = Path(__file__).resolve().parents[1]
OFFICE = ROOT / "tests/fikstury/office"


def _uruchom_cli(plik, wyjscie, tmp, atrapka, *, path=None, zachowaj=(), jezyk=None):
    env = os.environ.copy()
    if jezyk is not None:
        env["LANG"] = env["LC_ALL"] = jezyk
    env["ANONIMIZATOR_ATRAPA"] = str(atrapka)
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env["TMPDIR"] = str(tmp)
    if path is not None:
        env["PATH"] = str(path)
    command = [sys.executable, str(ROOT / "anonimizuj.py"), str(plik), "--wyjscie", str(wyjscie)]
    for wartosc in zachowaj:
        command.extend(("--zachowaj", wartosc))
    return subprocess.run(command, capture_output=True, text=True, env=env, check=False)


def _atrapka(tmp_path):
    path = tmp_path / "atrapa.json"
    path.write_text("[]\n", encoding="utf-8")
    return path


def test_docx_jest_konwertowany_i_anonimizowany(tmp_path):
    temp = tmp_path / "tymczasowe"
    temp.mkdir()
    output = tmp_path / "wynik"
    result = _uruchom_cli(
        OFFICE / "umowa.docx", output, temp, _atrapka(tmp_path),
        zachowaj=("Faktoria Testowa S.A.",),
    )

    assert result.returncode == 0, result.stderr
    text = (output / "strony.txt").read_text(encoding="utf-8")
    for leaked in ("GRYSBET", "Annę Zielińską", "1110002213", "1090 1014"):
        assert leaked not in text
    for preserved in ("Faktoria Testowa S.A.", "1 200 000 zł", "12 miesięcy", "0,45%", "02.12.2026"):
        assert preserved in text
    assert list(temp.iterdir()) == []


def test_xlsx_jest_eksportowany_do_csv_z_zachowaniem_wierszy(tmp_path):
    temp = tmp_path / "tymczasowe"
    temp.mkdir()
    output = tmp_path / "wynik"
    result = _uruchom_cli(OFFICE / "lista.xlsx", output, temp, _atrapka(tmp_path))

    assert result.returncode == 0, result.stderr
    text = (output / "strony.txt").read_text(encoding="utf-8")
    for leaked in ("ZIELONE ŁANY", "VELOMAR", "1110002236", "1110003336"):
        assert leaked not in text
    # LibreOffice zapisuje kwotę tak, jak jest wyświetlana: separator tysięcy to twarda spacja (U+00A0);
    # anonimizator nie przepisuje tekstu, więc kwota zostaje w tej postaci.
    for preserved in ("300\u00a0000,00 zł", "500\u00a0000,00 zł", "60 dni", "45 dni"):
        assert preserved in text
    assert re.search(r"(?m)^1;\[FIRMA ", text)
    assert list(temp.iterdir()) == []


def test_blad_konwersji_ma_kod_2_i_sprzata(tmp_path):
    # Plik z dowolnymi bajtami LibreOffice otwiera jako tekst i konwertuje bez błędu
    # (pomiar 11.12.2026), więc błąd konwersji odtwarza program soffice kończący się kodem 1.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    falszywy = bin_dir / "soffice"
    falszywy.write_text("#!/bin/sh\necho 'blad konwersji' >&2\nexit 1\n", encoding="utf-8")
    falszywy.chmod(0o755)
    temp = tmp_path / "tymczasowe"
    temp.mkdir()
    output = tmp_path / "wynik"
    result = _uruchom_cli(OFFICE / "umowa.docx", output, temp, _atrapka(tmp_path), path=bin_dir)

    assert result.returncode == 2, result.stderr
    assert "Obsługiwane są pliki .txt i .pdf" not in result.stderr
    assert not (output / "strony.txt").exists()
    assert list(temp.iterdir()) == []


def test_brak_soffice_ma_kod_2_komunikat_i_sprzata(tmp_path):
    temp = tmp_path / "tymczasowe"
    temp.mkdir()
    empty_path = tmp_path / "pusty-path"
    empty_path.mkdir()
    output = tmp_path / "wynik"
    result = _uruchom_cli(
        OFFICE / "umowa.docx", output, temp, _atrapka(tmp_path), path=empty_path,
    )

    assert result.returncode == 2
    assert "LibreOffice" in result.stderr or "soffice" in result.stderr
    assert not (output / "strony.txt").exists()
    assert list(temp.iterdir()) == []


def test_drugi_poziom_podzialu_dzieli_ucięta_polowke(monkeypatch):
    client = OllamaKlient("http://127.0.0.1:11434", "atrappowy")
    first, second, third = "GRYSBET", "ZIELONE ŁANY", "VELOMAR"
    text = first + "x" * 700 + second + "y" * 400 + third
    responses = [
        {"done_reason": "length", "message": {"content": "{}"}},
        {"message": {"content": json.dumps({"fragmenty": [{"tekst": first, "typ": "firma"}]})}},
        {"done_reason": "length", "message": {"content": "{}"}},
        {"message": {"content": json.dumps({"fragmenty": [{"tekst": second, "typ": "firma"}]})}},
        {"message": {"content": json.dumps({"fragmenty": [{"tekst": third, "typ": "firma"}]})}},
    ]
    monkeypatch.setattr(client, "_post", lambda _payload: responses.pop(0))

    fragments = client.fragmenty(text, [], "wykrycie")

    assert fragments == [
        {"tekst": first, "typ": "firma"},
        {"tekst": second, "typ": "firma"},
        {"tekst": third, "typ": "firma"},
    ]
    assert client.podzialy == 2
    assert responses == []


def test_drugi_poziom_podzialu_tez_ma_limit(monkeypatch):
    client = OllamaKlient("http://127.0.0.1:11434", "atrappowy")
    responses = iter([
        {"done_reason": "length", "message": {"content": "{}"}},
        {"done_reason": "length", "message": {"content": "{}"}},
        {"done_reason": "length", "message": {"content": "{}"}},
    ])
    monkeypatch.setattr(client, "_post", lambda _payload: next(responses))

    with pytest.raises(BladModelu):
        client.fragmenty("x" * 1000, [], "wykrycie")

    assert client.podzialy == 2


def test_xlsx_ma_polski_format_kwot_niezaleznie_od_locale_wywolujacego(tmp_path):
    # Pomiar 11.12.2026: LibreOffice formatuje kwoty według LANG; przy en_US kwota wychodzi jako
    # "300,000.00 zł", której reguła kwot nie chroni (tak było w CI na GitHubie).
    temp = tmp_path / "tymczasowe"
    temp.mkdir()
    output = tmp_path / "wynik"
    result = _uruchom_cli(OFFICE / "lista.xlsx", output, temp, _atrapka(tmp_path), jezyk="en_US.UTF-8")

    assert result.returncode == 0, result.stderr
    text = (output / "strony.txt").read_text(encoding="utf-8")
    assert "300\u00a0000,00 zł" in text and "500\u00a0000,00 zł" in text
    assert "300,000.00" not in text
