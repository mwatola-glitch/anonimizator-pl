import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT
FIXTURES = ROOT / "tests" / "fikstury"


def anonimizuj(teksty, zachowaj=(), model=None, naprawy=2):
    from anonimizator import anonimizuj as funkcja
    from tests.atrapa import AtrapaModelu

    return funkcja(teksty, list(zachowaj), model or AtrapaModelu(lambda *_: []), naprawy=naprawy)


def tylko(text):
    wynik = anonimizuj([text])
    return "\f".join(wynik.strony), wynik


def test_01_nip_suma_formaty_i_etykieta():
    base = "111000113"
    check = str(sum(int(c) * w for c, w in zip(base, (6, 5, 7, 2, 3, 4, 5, 6, 7))) % 11)
    assert check != "10"
    number = base + check
    for form in (number, f"{number[:3]}-{number[3:6]}-{number[6:8]}-{number[8:]}",
                 f"{number[:3]} {number[3:6]} {number[6:8]} {number[8:]}", f"PL{number}",
                 f"PL {number[:3]}-{number[3:6]}-{number[6:8]}-{number[8:]}"):
        out, _ = tylko(form)
        assert "[NIP]" in out
    out, _ = tylko("7251801106")
    assert out == "7251801106"
    out, _ = tylko("NIP: 7251801106")
    assert out == "NIP: [NIP]"


def test_02_pesel_i_kwota_nie_sa_pesel():
    base = "9521011234"
    check = str((10 - sum(int(c) * w for c, w in zip(base, (1, 3, 7, 9, 1, 3, 7, 9, 1, 3))) % 10) % 10)
    out, _ = tylko(base + check + " oraz 15000000000 zł")
    assert "[PESEL]" in out and "15000000000 zł" in out


def test_03_regon_9_i_14_sumy():
    def control(base, weights):
        value = sum(int(c) * w for c, w in zip(base, weights)) % 11
        return str(value if value < 10 else 0)
    a = "12345678"
    b = "1234567890123"
    out, _ = tylko(a + control(a, (8, 9, 2, 3, 4, 5, 6, 7)) + " " + b + control(b, (2, 4, 8, 5, 0, 9, 7, 3, 6, 1, 2, 4, 8)) + " 150000000")
    assert out.count("[REGON]") == 2 and "150000000" in out


def test_04_krs_etykieta_i_prefiks():
    out, _ = tylko("KRS 0000000019 oraz 0000000019")
    assert out.count("[KRS]") == 2


def test_05_iban_mod97_spacje_i_bez():
    bban = "109010140000071219812874"
    check = f"{98 - int(bban + '252100') % 97:02d}"
    iban = "PL" + check + bban
    spaced = " ".join((iban[:4], iban[4:8], iban[8:12], iban[12:16], iban[16:20], iban[20:24], iban[24:]))
    out, _ = tylko(spaced + " " + iban + " 12345678901234567890123456")
    assert out.count("[RACHUNEK]") == 2 and "12345678901234567890123456" in out


def test_06_telefon_z_etykieta_i_kwota_regresyjna():
    text = "+48 450 345 678; tel. 450 345 678; tel.: 450-345-678; kom. 450345678. Limit finansowania: 150 000 000 zł. Kwota 150000000 zł."
    out, _ = tylko(text)
    assert out.count("[TELEFON]") == 4
    assert "Limit finansowania: 150 000 000 zł" in out and "Kwota 150000000 zł" in out


def test_07_email_adres_i_numer_dokumentu():
    out, _ = tylko("a.b@example.test; ul. Piotrkowska 120 lok. 4, 90-006 Łódź; 90-006 Łódź; nr FT/2026/11/0457; Umowa nr 12/F/2025; aneks nr 3")
    assert "[EMAIL]" in out and out.count("[ADRES]") >= 2 and out.count("[NUMER]") == 2
    assert "aneks nr 3" in out


def test_08_modelowe_nazwy_zachowaj_i_kwoty_odrzucone():
    from tests.atrapa import AtrapaModelu
    model = AtrapaModelu(lambda *_: [{"tekst": "Faktor Testowy", "typ": "firma"}, {"tekst": "150 000 000 zł", "typ": "numer_umowy"}])
    wynik = anonimizuj(["Faktor Testowy limit 150 000 000 zł"], ["Faktor Testowy"], model)
    assert wynik.strony[0] == "Faktor Testowy limit 150 000 000 zł"
    assert wynik.raport["odrzucone_chronione"] >= 2
    model = AtrapaModelu(lambda *_: [{"tekst": "15 000 000 zł", "typ": "firma"}])
    wynik = anonimizuj(["15 000 000 zł"], [], model)
    assert "[FIRMA" not in "".join(wynik.strony)


def test_09_zmyslony_fragment_jest_odrzucony():
    from tests.atrapa import AtrapaModelu
    model = AtrapaModelu(lambda *_: [{"tekst": "Nieobecna Nazwa", "typ": "firma"}])
    wynik = anonimizuj(["Dokument bez tej nazwy."], model=model)
    assert wynik.raport["odrzucone_zmyslone"] == 1
    assert "Nieobecna Nazwa" not in "".join(wynik.strony)


def test_10_odmiana_osoby_i_numeracja_pierwszego_wystapienia():
    from tests.atrapa import AtrapaModelu
    model = AtrapaModelu(lambda text, *_: ([{"tekst": "Annę Zielińską", "typ": "osoba"}] if "Annę Zielińską" in text else []) + ([{"tekst": "Tomasza Kęsickiego", "typ": "osoba"}] if "Tomasza Kęsickiego" in text else []))
    wynik = anonimizuj(["Annę Zielińską; Anny Zielińskiej Annie Zielińskiej Anną Zielińską Anna Zielińska; Tomasza Kęsickiego Tomaszem Kęsickim Tomasz Kęsicki"], [], model)
    out = wynik.strony[0]
    assert out.count("[OSOBA 1]") == 5 and out.count("[OSOBA 2]") == 3


def test_11_firma_bez_formy_prawnej_ma_ten_sam_token():
    from tests.atrapa import AtrapaModelu
    model = AtrapaModelu(lambda text, *_: [{"tekst": "Grysbet Opole Sp. z o.o.", "typ": "firma"}] if "Grysbet" in text else [])
    out = anonimizuj(["Grysbet Opole Sp. z o.o. i Grysbet Opole"], [], model).strony[0]
    assert out.count("[FIRMA 1]") == 2


def test_12_bramka_naprawia_i_ogranicza_liczbe_prob(tmp_path):
    from tests.atrapa import AtrapaModelu
    model = AtrapaModelu(lambda text, _keep, pass_name: [{"tekst": "Qwerty", "typ": "osoba"}] if pass_name == "bramka" and "Qwerty" in text else [])
    result = anonimizuj(["Xyzabc Qwerty"], [], model)
    assert "Qwerty" not in result.strony[0] and result.raport["naprawy"] == 1 and result.bramka_ok
    kolejka = ["Pierwszy", "Drugi", "Trzeci"]
    def ciagle_nowe(text, _keep, pass_name):
        if pass_name == "wykrycie":
            return []
        for phrase in kolejka:
            if phrase in text:
                kolejka.remove(phrase)
                return [{"tekst": phrase, "typ": "firma"}]
        return []
    model = AtrapaModelu(ciagle_nowe)
    result = anonimizuj(["Pierwszy Drugi Trzeci"], [], model, naprawy=2)
    assert not result.bramka_ok and result.strony == [] and result.raport["naprawy"] == 2
    assert result.raport["bramka"]["powody"]


def test_13_bramka_wykrywa_naruszenie_zakresu_chronionego(monkeypatch):
    import anonimizator.bramka as bramka
    from tests.atrapa import AtrapaModelu
    calls = iter([["1 000 zł"], []])
    monkeypatch.setattr(bramka, "wartosci_chronione", lambda *args, **kwargs: next(calls))
    result = anonimizuj(["1 000 zł"], [], AtrapaModelu(lambda *_: []))
    assert not result.bramka_ok and result.strony == []


def test_14_kawalki_z_zakladka_wykrywaja_granice():
    from tests.atrapa import AtrapaModelu
    needle = "Nazwisko Na Granicy"
    text = "x" * 3890 + " " + needle + " " + "x" * 6000
    model = AtrapaModelu(lambda chunk, *_: [{"tekst": needle, "typ": "firma"}] if needle in chunk else [])
    result = anonimizuj([text], [], model)
    assert "[FIRMA 1]" in result.strony[0] and needle not in result.strony[0]
    assert all(len(call[0]) <= 4000 for call in model.wywolania)


def test_15_adres_modelu_wylacznie_lokalny():
    from anonimizator.model import sprawdz_url
    for url in ("http://127.0.0.1:11434", "http://localhost:11434", "http://[::1]:11434"):
        assert sprawdz_url(url)
    with pytest.raises(ValueError):
        sprawdz_url("http://example.com:11434")


def test_16_cli_txt_pdf_slad_raport_i_pdf_bez_tekstu(tmp_path):
    source = tmp_path / "in.txt"
    source.write_text("Jan Kowalski\fAnna Nowak", encoding="utf-8")
    candidates = tmp_path / "candidates.json"
    candidates.write_text(json.dumps([{"tekst": "Jan Kowalski", "typ": "osoba"}, {"tekst": "Anna Nowak", "typ": "osoba"}]), encoding="utf-8")
    env = dict(os.environ, ANONIMIZATOR_ATRAPA=str(candidates), PYTHONPATH=f"{ROOT}:{os.environ.get('PYTHONPATH', '')}")
    outdir = tmp_path / "result"
    trace = tmp_path / "slad.json"
    run = subprocess.run([sys.executable, str(PKG / "anonimizuj.py"), str(source), "--wyjscie", str(outdir), "--slad", str(trace)], env=env, capture_output=True, text=True)
    assert run.returncode == 0
    assert len((outdir / "strony.txt").read_text(encoding="utf-8").split("\f")) == 2
    report = json.loads((outdir / "raport.json").read_text(encoding="utf-8"))
    assert all(value not in json.dumps(report, ensure_ascii=False) for value in ("Jan Kowalski", "Anna Nowak"))
    assert trace.stat().st_mode & 0o777 == 0o600
    pdfout = tmp_path / "pdf"
    pdf = subprocess.run([sys.executable, str(PKG / "anonimizuj.py"), str(FIXTURES / "pdf/faktor-testowy/umowa.pdf"), "--wyjscie", str(pdfout)], env=env, capture_output=True, text=True)
    assert pdf.returncode == 0 and (pdfout / "raport.json").is_file()
    empty = subprocess.run([sys.executable, str(PKG / "anonimizuj.py"), str(FIXTURES / "pdf/text/obraz.pdf"), "--wyjscie", str(tmp_path / "empty")], env=env, capture_output=True, text=True)
    assert empty.returncode == 5


def test_17_fikstury_maja_poprawne_sumy_i_spojne_metadane():
    from tests.fikstury.generuj import DOCS, generuj
    generuj()
    docs = sorted(DOCS.glob("*.txt"))
    assert len(docs) == 13
    for path in docs:
        text = path.read_text(encoding="utf-8")
        data = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        for field in ("znika", "zostaje"):
            assert all(item["napis"] in text if isinstance(item, dict) else item in text for item in data[field])
    # Niezależne sprawdzenie checksumów, bez użycia funkcji generatora.
    for path in docs:
        data = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        for item in data["znika"]:
            raw, kind = item["napis"], item["typ"]
            if kind == "nip":
                digits = re.sub(r"\D", "", raw)
                assert len(digits) == 10
                assert sum(int(c) * w for c, w in zip(digits[:9], (6, 5, 7, 2, 3, 4, 5, 6, 7))) % 11 == int(digits[-1])
            elif kind == "regon":
                digits = re.sub(r"\D", "", raw)
                weights = (8, 9, 2, 3, 4, 5, 6, 7) if len(digits) == 9 else (2, 4, 8, 5, 0, 9, 7, 3, 6, 1, 2, 4, 8)
                control = sum(int(c) * w for c, w in zip(digits[:-1], weights)) % 11
                assert int(digits[-1]) == (0 if control == 10 else control)
            elif kind == "rachunek":
                digits = re.sub(r"\D", "", raw)
                assert len(digits) == 26 and int(digits[2:] + "2521" + digits[:2]) % 97 == 1


def test_18_atrapa_idealna_bez_wyciekow_i_szkod():
    from anonimizator import anonimizuj
    from tests.atrapa import AtrapaModelu, idealna
    from tests.fikstury.generuj import DOCS, generuj
    generuj()
    for txt in sorted(DOCS.glob("*.txt")):
        data = json.loads(txt.with_suffix(".json").read_text(encoding="utf-8"))
        text = txt.read_text(encoding="utf-8")
        result = anonimizuj(text.split("\f"), data["zachowaj"], AtrapaModelu(idealna(data)))
        assert result.bramka_ok, txt.name
        output = "\f".join(result.strony)
        for item in data["znika"]:
            value, typ = item["napis"], item["typ"]
            if typ == "osoba":
                assert not any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", output) for word in value.split()), (txt.name, value)
            elif typ == "firma":
                short = re.sub(r"\s+(?:Sp\.|S\.A\.).*$", "", value)
                assert value not in output and short not in output, (txt.name, value)
            else:
                assert value not in output, (txt.name, value)
        assert all(value in output for value in data["zostaje"]), txt.name
        if txt.name == "07-umowa.txt":
            tokens = {x.oryginal: x.zamiennik for x in result.zamiany}
            assert tokens["Katarzynę Wróbel"] != tokens["Piotra Wróbla"]


def test_19_kwota_nie_chroni_nip_telefonu_ani_rachunku():
    text = "1  Velomar Logistics S.A.        1110001136        1 200 000 zł        60 dni\nKontakt: tel. 450 345 678, 2 500 zł opłaty\nrachunek PL61 1090 1014 0000 0712 1981 2874 1 000 zł"
    result = anonimizuj([text])
    out = result.strony[0]
    assert result.bramka_ok
    assert "[NIP]" in out and "[TELEFON]" in out and "[RACHUNEK]" in out
    assert "1 200 000 zł" in out and "2 500 zł" in out and "1 000 zł" in out and "60 dni" in out


def test_20_vat_unii_zagraniczny_jest_zamieniany():
    out, result = tylko("DE123456789 oraz IT12345678901")
    assert result.bramka_ok and out == "[NIP] oraz [NIP]"


def test_21_zakresy_kwot_chronia_dokladnie_liczbe_z_waluta():
    from anonimizator.chronione import zakresy_chronione
    text = "150 000 000 zł; 150000000 zł; 850 000,00 PLN; 1.200.000 zł; 2 500 zł; 1110001136        1 200 000 zł"
    protected = [value for _, _, value in zakresy_chronione(text)]
    assert protected == ["150 000 000 zł", "150000000 zł", "850 000,00 PLN", "1.200.000 zł", "2 500 zł", "1 200 000 zł"]


def test_22_firmy_bez_modelu_pomijaja_zachowaj_i_slowa_stop():
    text = "Odbiorcy zaakceptowani: Velomar Logistics S.A., Drewlinex Kalisz Sp. z o.o..\nODBIORCA TESTOWY ALFA SP. Z O.O.\nFaktoria Testowa S.A.\nGrysbet Opole Sp. z o.o. i Grysbetu\nUmowa z Velomar Logistics S.A."
    result = anonimizuj([text], ["Faktoria Testowa S.A."])
    out = result.strony[0]
    assert result.bramka_ok
    assert out.count("[FIRMA ") == 6
    assert "Odbiorcy zaakceptowani:" in out and "Umowa z" in out and "Faktoria Testowa S.A." in out
    assert "Grysbetu" not in out and "Velomar Logistics" not in out and "Drewlinex Kalisz" not in out
    assert "ODBIORCA TESTOWY ALFA SP. Z O.O." not in out


def test_23_osoby_bez_modelu_lacza_formy_i_zachowuja_etykiety():
    text = "reprezentowaną przez Annę Marię Zielińską - Prezesa Zarządu. Piotr Wróbel, Piotra Wróbla, Piotrze Wróblu. Michał Dąbrowski, Michale Dąbrowskim. Dorota Mróz, Dorocie Mróz. Pani Joanna Pawlak.\nLp. Nazwa | % Zaliczki Max"
    result = anonimizuj([text])
    out = result.strony[0]
    assert result.bramka_ok
    assert "Annę Marię Zielińską" not in out and "[OSOBA 1]" in out
    assert set(re.findall(r"\[OSOBA \d+\]", out)) == {f"[OSOBA {i}]" for i in range(1, 6)}
    assert "Pani [OSOBA 5]" in out
    assert "Lp. Nazwa | % Zaliczki Max" in out


def test_24_trzynascie_fikstur_bez_modelu_bez_wyciekow_i_szkod():
    from tests.fikstury.generuj import DOCS, generuj
    from tests.atrapa import AtrapaModelu
    generuj()
    docs = sorted(DOCS.glob("*.txt"))
    assert len(docs) == 13
    for txt in docs:
        data = json.loads(txt.with_suffix(".json").read_text(encoding="utf-8"))
        result = anonimizuj(txt.read_text(encoding="utf-8").split("\f"), data["zachowaj"], AtrapaModelu(lambda *_: []))
        assert result.bramka_ok, txt.name
        output = "\f".join(result.strony)
        leaks, damages = __import__("ocena")._metryki(output, data)
        assert (leaks, damages) == (0, 0), (txt.name, leaks, damages)


def test_25_trzynascie_fikstur_atrapa_idealna_bez_wyciekow_i_szkod():
    from anonimizator import anonimizuj
    from tests.atrapa import AtrapaModelu, idealna
    from tests.fikstury.generuj import DOCS, generuj
    generuj()
    for txt in sorted(DOCS.glob("*.txt")):
        data = json.loads(txt.with_suffix(".json").read_text(encoding="utf-8"))
        result = anonimizuj(txt.read_text(encoding="utf-8").split("\f"), data["zachowaj"], AtrapaModelu(idealna(data)))
        assert result.bramka_ok, txt.name
        output = "\f".join(result.strony)
        leaks, damages = __import__("ocena")._metryki(output, data)
        assert (leaks, damages) == (0, 0), (txt.name, leaks, damages)


def test_26_ocena_bez_modelu_wypisuje_wiersze_dokumentow(tmp_path, capsys):
    from ocena import main
    from tests.fikstury.generuj import DOCS, generuj
    generuj()
    assert main([str(DOCS), "--bez-modelu"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 15
    assert lines[0].startswith("model | dokument | bramka OK/STOP | wycieki | szkody | naprawy | czas")
    assert all(" | " in line for line in lines[1:])


def test_27_osoby_po_formie_grzecznosciowej_zostaja_w_calosci():
    out, _ = tylko("Proszę o kontakt z Panią Jadwigą Sobczak. poręczenie Pana Stanisława Pietrzaka")
    assert "Panią [OSOBA 1]." in out
    assert "Pana [OSOBA 2]" in out
    assert "Jadwigą Sobczak" not in out and "Stanisława Pietrzaka" not in out


def test_28_osoba_regulowa_rozszerza_odmiane_na_wszystkie_formy():
    out, _ = tylko("Rafał Kubiak podpisał umowę. Do Kubiaka należy też wniosek, a Rafałowi przysługuje głos.")
    assert out == "[OSOBA 1] podpisał umowę. Do [OSOBA 1] należy też wniosek, a [OSOBA 1] przysługuje głos."


def test_29_dwuczlonowe_nazwisko_z_lacznikiem_ma_odmiane():
    out, _ = tylko("Halina Nowak-Wiśniewska i Haliny Nowak-Wiśniewskiej")
    assert out == "[OSOBA 1] i [OSOBA 1]"


def test_30_adres_konczy_sie_przed_koncem_linii_i_krs_regula_dziala():
    out, _ = tylko("ul. Długa 5, 00-238 Warszawa\nKRS 0000000019")
    assert out == "[ADRES]\n[KRS]"


def test_31_firma_nachodzaca_na_zachowaj_jest_odrzucona():
    out, result = tylko_zachowaj("Zarząd Faktoria Testowa S.A. zatwierdził limit", ["Faktoria Testowa S.A."])
    assert out == "Zarząd Faktoria Testowa S.A. zatwierdził limit"
    assert result.bramka_ok


def tylko_zachowaj(text, zachowaj):
    wynik = anonimizuj([text], zachowaj)
    return "\f".join(wynik.strony), wynik


def test_32_powod_bramki_wskazuje_warstwe_osoby(monkeypatch):
    import anonimizator as package
    from tests.atrapa import AtrapaModelu

    original = package._wszystkie_kandydaty
    def controlled(teksty, zachowaj, klient, przejscie, liczniki):
        if przejscie == "wykrycie":
            return []
        return [{"tekst": "Anna Kowalska", "typ": "osoba", "zrodlo": "osoby", "strona": 1}]
    monkeypatch.setattr(package, "_wszystkie_kandydaty", controlled)
    result = anonimizuj(["tekst"], model=AtrapaModelu(lambda *_: []), naprawy=0)
    assert any("osoby" in reason for reason in result.raport["bramka"]["powody"])
    monkeypatch.setattr(package, "_wszystkie_kandydaty", original)


def test_33_rdzen_firmy_dopasowuje_wielkosc_liter():
    out, _ = tylko("TERMOWIT RZESZÓW SP. Z O.O. i Termowit Rzeszów")
    assert out == "[FIRMA 1] i [FIRMA 1]"


def test_34_osoba_zapisana_wielkimi_literami_jest_wykrywana():
    out, _ = tylko("Prezes Zarządu: WOJCIECH KACZMAREK")
    assert out == "Prezes Zarządu: [OSOBA 1]"


def test_35_zagraniczne_formy_prawne_sa_wykrywane():
    out, _ = tylko("Nordic Pallets AB; Schmidt Transporte AG; Kovo Brno s.r.o.")
    assert out == "[FIRMA 1]; [FIRMA 2]; [FIRMA 3]"


def test_36_prefiksy_firm_bez_formy_prawnej_sa_wykrywane():
    out, _ = tylko("odbiorca: Spółdzielnia Pracy Dolina Bugu; PPHU Edward Lis")
    assert out == "odbiorca: [FIRMA 1]; [FIRMA 2]"


def test_37_tytul_po_panie_nie_jest_osoba():
    out, _ = tylko("Szanowny Panie Prezesie,")
    assert out == "Szanowny Panie Prezesie,"


def test_38_etykiety_telefonu_sa_ogolne_a_kwota_pozostaje():
    text = "Informację przekazano telefonicznie pod numer 450 534 221. telefon kontaktowy: 450 534 221; nr 450 534 221. Opłata nr 3 wynosi 450 534 221 zł"
    out, _ = tylko(text)
    assert out == "Informację przekazano telefonicznie pod numer [TELEFON]. telefon kontaktowy: [TELEFON]; nr [TELEFON]. Opłata nr 3 wynosi 450 534 221 zł"


def test_39_skrot_pp_nie_jest_zwrotem_grzecznosciowym():
    # Przypadek z 10.12.2026: „1,95 p.p. Okres finansowania” dawało „p.p. [OSOBA 3] finansowania”.
    tekst = "Odsetki: WIBOR 1M + 1,95 p.p. Okres finansowania: 120 dni. Marża 2,1 p. p. Prowizja bez zmian."
    out, wynik = tylko(tekst)
    assert wynik.bramka_ok and out == tekst
    out, _ = tylko("Zgodnie z ustaleniami z p. Kowalską przesyłam zestawienie.")
    assert out == "Zgodnie z ustaleniami z p. [OSOBA 1] przesyłam zestawienie."
