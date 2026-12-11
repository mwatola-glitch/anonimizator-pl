"""Regresje rundy 5 na całkowicie fikcyjnych danych."""

import json
import os
import re
import subprocess
import sys

import pytest

from anonimizator import anonimizuj
from anonimizator.chronione import zakresy_chronione
from anonimizator.model import BladModelu, OllamaKlient
from tests.atrapa import AtrapaModelu


ROOT = os.path.dirname(os.path.dirname(__file__))


def test_w1_pdf_raw_chroni_piec_firm_bez_szkody(tmp_path):
    model_path = tmp_path / "atrapa.json"
    model_path.write_text("[]", encoding="utf-8")
    output = tmp_path / "wynik"
    env = os.environ.copy()
    env["ANONIMIZATOR_ATRAPA"] = str(model_path)
    env["PYTHONPATH"] = ROOT + os.pathsep + env.get("PYTHONPATH", "")

    result = subprocess.run(
        [sys.executable, os.path.join(ROOT, "anonimizuj.py"),
         os.path.join(ROOT, "tests/fikstury/pdf/tabela/lista-odbiorcow.pdf"),
         "--wyjscie", str(output)],
        capture_output=True, text=True, env=env, check=False,
    )

    assert result.returncode == 0, result.stderr
    text = (output / "strony.txt").read_text(encoding="utf-8")
    for leaked in (
        "GRYSBET", "ZIELONE ŁANY", "FARMA ZIELONY KŁOS", "TRANSBAŁT",
        "DREWLINEX ZESPÓŁ", "TARTAKÓW KALISZ", "1110002213",
    ):
        assert leaked not in text
    for preserved in (
        "Data wygenerowania dokumentu: 2026-10-02", "500000", "300000",
        "60 dni", "45 dni", "90 dni",
    ):
        assert preserved in text
    assert len(set(re.findall(r"\[FIRMA \d+\]", text))) == 5


def test_w2_zagraniczne_formy_prawne_sa_wykrywane_bez_spa_slownikowego():
    text = (
        "2  VELOMAR GIUNTINI SPA  1110001136\n"
        "3  TERMOPLAST ITALIA SRL\n"
        "7  ADRIAMOL Croatia D.o.o\n"
        "11 ADRIAMOL d.o.o.\n"
        "12 NORDIC PALLETS SE\n"
        "c/o Nordic Pallets Hungary Logistics Kft\n"
        "Ośrodek oferuje zabiegi spa i saunę."
    )
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []), naprawy=0)
    output = result.strony[0]

    for leaked in (
        "VELOMAR", "GIUNTINI", "TERMOPLAST", "ADRIAMOL", "Croatia",
        "NORDIC", "Nordic", "Hungary Logistics",
    ):
        assert leaked not in output
    for row in ("2", "3", "7", "11", "12"):
        assert re.search(rf"(?m)^{row}\s+\[FIRMA \d+\]", output)
    assert re.search(r"(?m)^c/o\s+\[FIRMA \d+\]", output)
    assert "Ośrodek oferuje zabiegi spa i saunę." in output


def test_w3_dwie_firmy_skleiowane_spojnikiem_dostaja_osobne_tokeny():
    text = "GRYSBET SPÓŁKA AKCYJNA i ZIELONE ŁANY SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ"
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []), naprawy=0)
    assert result.strony == ["[FIRMA 1] i [FIRMA 2]"]


def test_w4_kw_jest_zamieniane_i_brama_akceptuje_token():
    text = "hipoteka (KW ZZ9Z/00012345/6 i ZZ8Z/00098765/4)"
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []), naprawy=0)
    assert result.bramka_ok
    assert result.strony == ["hipoteka (KW [KW] i [KW])"]
    assert result.raport["zamiany_wg_typu"]["kw"] == 2


def test_w5_kwoty_datyy_pp_i_rok_obrotowy_sa_chronione():
    values = [
        "3 600 000,00 złotych", "3.600.000 złotych", "500 000 złote",
        "100 000 złotego", "10 000 euro", "1,58 mln zł", "5 mln zł",
        "100 tys. zł", "2026-10-02", "2026-10-02 10:15", "02-10-2026",
        "2022/23", "4,7 p.p.",
    ]
    found = {value for _, _, value in zakresy_chronione(" | ".join(values))}
    assert found == set(values)
    assert zakresy_chronione("788/2018/00000049/00") == []

    text = "w kwocie 3 600 000,00 złotych"
    model = AtrapaModelu(lambda chunk, _keep, _pass: (
        [{"tekst": "3 600 000,00", "typ": "kontakt"}] if "3 600 000,00" in chunk else []
    ))
    result = anonimizuj([text], [], model, naprawy=0)
    assert result.strony == [text]


def test_w6_wzorce_firm_maja_granice_wyrazu():
    ing_text = "Kredyt w ING oraz leasing i faktoring"
    ing = anonimizuj(
        [ing_text], [],
        AtrapaModelu(lambda chunk, _keep, _pass: [{"tekst": "ING", "typ": "firma"}] if "ING" in chunk else []),
        naprawy=0,
    )
    assert ing.strony == ["Kredyt w [FIRMA 1] oraz leasing i faktoring"]

    kras_text = "Odbiorca Kras sp. z o.o.; Kras, KRAS, krasnal i Krasnystaw"
    kras = anonimizuj(
        [kras_text], [],
        AtrapaModelu(lambda chunk, _keep, _pass: [{"tekst": "Kras sp. z o.o.", "typ": "firma"}] if "Kras sp. z o.o." in chunk else []),
        naprawy=0,
    )
    assert kras.strony == ["Odbiorca [FIRMA 1]; [FIRMA 1], [FIRMA 1], krasnal i Krasnystaw"]

    zostaje = anonimizuj(
        ["Kredyt w ING, INGO, ING2, leasing i faktoring"], [],
        AtrapaModelu(lambda chunk, _keep, _pass: [{"tekst": "ING", "typ": "firma"}] if "ING" in chunk else []),
        naprawy=0,
    )
    assert zostaje.strony == ["Kredyt w [FIRMA 1], INGO, ING2, leasing i faktoring"]


def test_w7_fragmenty_bez_cech_typu_sa_odrzucane():
    text = "Oznaczenia: [D] wynika z dokumentu, [H] hipoteza; notatki w Pipedrive"
    fragments = [
        {"tekst": "[D]", "typ": "identyfikator"},
        {"tekst": "[H]", "typ": "numer_umowy"},
        {"tekst": "Pipedrive", "typ": "kontakt"},
    ]
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: fragments), naprawy=0)
    assert result.strony == [text]
    assert result.raport["odrzucone_niezgodne_z_typem"] == 3


def test_w8_numer_wiersza_nie_wchodzi_do_nazwy_firmy():
    text = "1 GRYSBET SPÓŁKA AKCYJNA 1110002213 500000"
    result = anonimizuj([text], [], AtrapaModelu(lambda *_: []), naprawy=0)
    assert result.strony == ["1 [FIRMA 1] [NIP] 500000"]


def test_w9_ollama_dzieli_nieprawidlowa_odpowiedz_i_raportuje_podzialy(monkeypatch):
    client = OllamaKlient("http://127.0.0.1:11434", "atrappowy")
    left = "GRYSBET"
    right = "ZIELONE ŁANY"
    text = left + "x" * 700 + right
    responses = [
        {"done_reason": "length", "message": {"content": '{"fragmenty": [{"tekst"'}},
        {"message": {"content": json.dumps({"fragmenty": [{"tekst": left, "typ": "firma"}]})}},
        {"message": {"content": json.dumps({"fragmenty": [{"tekst": right, "typ": "firma"}]})}},
    ]
    payloads = []

    def post(payload):
        payloads.append(payload)
        return responses.pop(0)

    monkeypatch.setattr(client, "_post", post)
    fragments = client.fragmenty(text, [], "wykrycie")
    assert fragments == [
        {"tekst": left, "typ": "firma"}, {"tekst": right, "typ": "firma"},
    ]
    assert client.podzialy == 1
    assert all(payload["options"]["num_predict"] == 4096 for payload in payloads)

    retrying = OllamaKlient("http://127.0.0.1:11434", "atrappowy")
    failed_responses = iter([
        {"done_reason": "length", "message": {"content": '{"fragmenty": [{"tekst"'}},
        {"done_reason": "length", "message": {"content": '{"fragmenty": [{"tekst"'}},
        {"done_reason": "length", "message": {"content": '{"fragmenty": [{"tekst"'}},
    ])
    monkeypatch.setattr(retrying, "_post", lambda _payload: next(failed_responses))
    with pytest.raises(BladModelu):
        retrying.fragmenty(text, [], "wykrycie")

    report_client = AtrapaModelu(lambda *_: [])
    report = anonimizuj(["tekst fikcyjny"], [], report_client, naprawy=0).raport
    assert "podzialy" in report
    assert report["podzialy"] == 0
