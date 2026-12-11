"""Regresje rundy 6 na całkowicie fikcyjnych danych."""

import os
import re
import subprocess
import sys
import shutil

from anonimizator import anonimizuj
from anonimizator import bramka
from tests.atrapa import AtrapaModelu


ROOT = os.path.dirname(os.path.dirname(__file__))


def test_w1_modelowe_terminy_umowne_i_skroty_nie_sa_podmieniane():
    text = (
        "Klient przekazuje Faktorowi wierzytelności od Odbiorców. "
        "Umowę podpisuje Prezes Zarządu. Zaległości wobec ZUS lub US. "
        "Kurs średni NBP. Imię i nazwisko: ____; Nazwa Banku: ____. "
        "Pełnomocnik: Anna Zielińska, GRYSBET SPÓŁKA AKCYJNA."
    )
    fragments = [
        ("Klient", "firma"), ("Faktorowi", "firma"), ("Odbiorców", "firma"),
        ("Umowę", "osoba"), ("Prezes", "firma"), ("Zarządu", "osoba"),
        ("ZUS", "firma"), ("US", "firma"), ("NBP", "firma"),
        ("Imię", "osoba"), ("Nazwa", "firma"),
        ("Anna Zielińska", "osoba"), ("GRYSBET SPÓŁKA AKCYJNA", "firma"),
    ]
    model = AtrapaModelu(lambda chunk, _keep, _pass: [
        {"tekst": value, "typ": kind} for value, kind in fragments if value in chunk
    ])
    result = anonimizuj([text], [], model, naprawy=0)
    expected = text.replace("Anna Zielińska", "[OSOBA 1]").replace(
        "GRYSBET SPÓŁKA AKCYJNA", "[FIRMA 1]"
    )
    assert result.bramka_ok
    assert result.strony == [expected]
    assert result.raport["odrzucone_terminy"] == 11

    second = "umowa faktoringu i Faktoring odwrotny"
    result = anonimizuj(
        [second], [],
        AtrapaModelu(lambda chunk, _keep, _pass: [
            {"tekst": "faktoringu", "typ": "osoba"}
        ] if "faktoringu" in chunk else []),
        naprawy=0,
    )
    assert result.strony == [second]


def test_w2_raw_tabela_w_cudzyslowach_zachowuje_numery_wierszy(tmp_path):
    output = os.path.join(ROOT, "tests/fikstury/pdf/tabela/lista-odbiorcow-tak-nie.pdf")
    model_path = str(tmp_path / "atrapa.json")
    with open(model_path, "w", encoding="utf-8") as file:
        file.write("[]\n")
    result_dir = str(tmp_path / "wynik")
    env = os.environ.copy()
    env["ANONIMIZATOR_ATRAPA"] = model_path
    env["PYTHONPATH"] = ROOT + os.pathsep + env.get("PYTHONPATH", "")
    try:
        result = subprocess.run(
            [sys.executable, os.path.join(ROOT, "anonimizuj.py"), output,
             "--wyjscie", result_dir], capture_output=True, text=True, env=env,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        text = open(os.path.join(result_dir, "strony.txt"), encoding="utf-8").read()
        for leaked in ("GRYSBET", "ZIELONE ŁANY", "FARMA ZIELONY KŁOS", "VELOMAR"):
            assert leaked not in text
        assert "Nie" in text and "Tak" in text
        for row in range(1, 5):
            assert re.search(rf"(?m)^\s*{row}\s+\[FIRMA \d+\]", text)
        assert len(set(re.findall(r"\[FIRMA \d+\]", text))) == 4
    finally:
        os.unlink(model_path)
        shutil.rmtree(result_dir, ignore_errors=True)

    old = os.path.join(ROOT, "tests/fikstury/pdf/tabela/lista-odbiorcow.pdf")
    old_dir = str(tmp_path / "wynik-stara")
    env["ANONIMIZATOR_ATRAPA"] = model_path
    with open(model_path, "w", encoding="utf-8") as file:
        file.write("[]\n")
    try:
        result = subprocess.run(
            [sys.executable, os.path.join(ROOT, "anonimizuj.py"), old,
             "--wyjscie", old_dir], capture_output=True, text=True, env=env,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        text = open(os.path.join(old_dir, "strony.txt"), encoding="utf-8").read()
        assert len(set(re.findall(r"\[FIRMA \d+\]", text))) == 5
    finally:
        os.unlink(model_path)
        shutil.rmtree(old_dir, ignore_errors=True)


def test_w3_napisy_rozstrzelone_sa_wykrywane_i_bramkowane():
    first = "P O R Ó W N A N I E O F E R T D L A G R Y S B E T S P . Z O . O ."
    result = anonimizuj([first], [], AtrapaModelu(lambda *_: []), naprawy=0)
    assert result.strony == ["[FIRMA 1]"]

    second = "R A P O R T D L A V E L O M A R\nOdbiorca: VELOMAR S.A. z siedzibą w Opolu"
    result = anonimizuj([second], [], AtrapaModelu(lambda *_: []), naprawy=0)
    assert result.strony == ["[FIRMA 1]\nOdbiorca: [FIRMA 2] z siedzibą w Opolu"]
    assert bramka.powody_rozstrzelonych(
        [second], [{"tekst": "VELOMAR S.A.", "typ": "firma", "strona": 1}]
    ) == ["napis rozstrzelony, strona 1"]

    for control in ("Tabela 1 2 3 4 5 6 7 8", "a w z i o u"):
        result = anonimizuj([control], [], AtrapaModelu(lambda *_: []), naprawy=0)
        assert result.strony == [control]


def test_w4_nipy_i_rachunki_moga_miec_pojedyncze_przelamanie():
    nip = "NIP: 111-000-11-\n36, kapitał zakładowy 50 000 zł"
    result = anonimizuj([nip], [], AtrapaModelu(lambda *_: []), naprawy=0)
    assert result.strony == ["NIP: [NIP], kapitał zakładowy 50 000 zł"]

    account = "prosimy o przelew na rachunek nr 61 1090 1014 0000 0712\n1981 2874 do dnia 12.03.2026"
    result = anonimizuj([account], [], AtrapaModelu(lambda *_: []), naprawy=0)
    assert result.strony == ["prosimy o przelew na rachunek nr [RACHUNEK] do dnia 12.03.2026"]

    control = "1110002213 500000\n0 PLN"
    result = anonimizuj([control], [], AtrapaModelu(lambda *_: []), naprawy=0)
    assert result.strony == ["[NIP] 500000\n0 PLN"]


def test_w5_bank_spoldzielczy_z_miejscowoscia_jest_firma():
    cases = (
        ("prowadzony przez Bank Spółdzielczy w Grysbetowie w ciągu 14 dni", "Bank Spółdzielczy w Grysbetowie"),
        ("prowadzony przez Bank Społdzielczy w Grysbetowie w ciągu 14 dni", "Bank Społdzielczy w Grysbetowie"),
        ("prowadzony przez Banku Spółdzielczym w Grysbetowie w ciągu 14 dni", "Banku Spółdzielczym w Grysbetowie"),
    )
    for prefix, bank in cases:
        result = anonimizuj([prefix], [], AtrapaModelu(lambda *_: []), naprawy=0)
        assert result.strony == [prefix.replace(bank, "[FIRMA 1]")]


def test_w6_rozszerzone_formy_prawne_i_nawiasy_w_nazwie():
    for text in (
        "usługi świadczy NORDIC PALLETS (EUROPE) S.A R.L. ET CIE, S.C.A. na rzecz Zastawcy",
        "usługi świadczy NORDIC PAYMENTS EUROPE LIMITED na rzecz Zastawcy",
    ):
        result = anonimizuj([text], [], AtrapaModelu(lambda *_: []), naprawy=0)
        assert result.strony == [text.replace(
            text[text.index("NORDIC"):text.index(" na rzecz")], "[FIRMA 1]"
        )]
    text = "Velomar Holding S.à r.l. jest wspólnikiem"
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []), naprawy=0)
    assert result.strony == ["[FIRMA 1] jest wspólnikiem"]
