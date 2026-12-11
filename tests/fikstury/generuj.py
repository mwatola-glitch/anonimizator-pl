"""Deterministyczne fikstury: fikcyjne dokumenty finansowe i lista napisów, które mają zniknąć albo zostać.

Wszystkie dane są zmyślone, ale numery mają poprawne sumy kontrolne, więc mogłyby należeć do kogoś prawdziwego.
Dlatego każdy numer jest sprawdzony w rejestrze (stan na 11.12.2026):
- NIP i REGON: brak podmiotu w wyszukiwarce GUS BIR (obejmuje także jednoosobowe działalności);
- KRS 0000000019: brak wpisu w rejestrach P i S w API KRS;
- rachunek: brak w wykazie podatników VAT („biała lista”);
- telefony: zakresy z rezerwy Prezesa UKE (tabele numeracji PLMN i PSTN), nieprzydzielone operatorom;
- PESEL: data urodzenia w styczniu 2095, więc nie należy do żyjącej osoby;
- e-maile: domeny `.example` i `.test` (zastrzeżone w RFC 2606);
- nazwy firm: bez trafień w bazie około 107 tys. polskich spółek; to sprawdzenie częściowe, bo nie obejmuje wszystkich firm.
Nowy numer albo nazwa w fiksturach wymaga tego samego sprawdzenia.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "dokumenty"
OSOBY = {
    "Anna Zielińska": ["Anna Zielińska", "Anny Zielińskiej", "Annie Zielińskiej", "Annę Zielińską", "Anną Zielińską", "Annie Zielińskiej"],
    "Tomasz Kęsicki": ["Tomasz Kęsicki", "Tomasza Kęsickiego", "Tomaszowi Kęsickiemu", "Tomasza Kęsickiego", "Tomaszem Kęsickim", "Tomaszu Kęsickim"],
    "Joanna Pawlak": ["Joanna Pawlak", "Joanny Pawlak", "Joannie Pawlak", "Joannę Pawlak", "Joanną Pawlak", "Joannie Pawlak"],
    "Grzegorz Nowicki": ["Grzegorz Nowicki", "Grzegorza Nowickiego", "Grzegorzowi Nowickiemu", "Grzegorza Nowickiego", "Grzegorzem Nowickim", "Grzegorzu Nowickim"],
    "Katarzyna Wróbel": ["Katarzyna Wróbel", "Katarzyny Wróbel", "Katarzynie Wróbel", "Katarzynę Wróbel", "Katarzyną Wróbel", "Katarzynie Wróbel"],
    "Piotr Wróbel": ["Piotr Wróbel", "Piotra Wróbla", "Piotrowi Wróblowi", "Piotra Wróbla", "Piotrem Wróblem", "Piotrze Wróblu"],
    "Michał Dąbrowski": ["Michał Dąbrowski", "Michała Dąbrowskiego", "Michałowi Dąbrowskiemu", "Michała Dąbrowskiego", "Michałem Dąbrowskim", "Michale Dąbrowskim"],
    "Dorota Mróz": ["Dorota Mróz", "Doroty Mróz", "Dorocie Mróz", "Dorotę Mróz", "Dorotą Mróz", "Dorocie Mróz"],
}
FIRMY = {
    "Grysbet Opole": ("Grysbet Opole Sp. z o.o.", "Grysbet Opole"),
    "Velomar Logistics": ("Velomar Logistics S.A.", "Velomar Logistics"),
    "Zielony Kłos": ("Zielony Kłos Sp. z o.o.", "Zielony Kłos"),
    "Termoplast Wielkopolska": ("Termoplast Wielkopolska Sp. j.", "Termoplast Wielkopolska"),
    "Hurtownia Spożywcza Grzybek i Wspólnicy": ("Hurtownia Spożywcza Grzybek i Wspólnicy Sp. k.", "Hurtownia Spożywcza Grzybek i Wspólnicy"),
    "Drewlinex Kalisz": ("Drewlinex Kalisz Sp. z o.o.", "Drewlinex Kalisz"),
    "Transbałt": ("Transbałt S.A.", "Transbałt"),
}
PRZYDZIAL = [
    ("S1", "FT", "Grysbet Opole", "Anna Zielińska", "Tomasz Kęsicki", "Joanna Pawlak", ["Velomar Logistics", "Zielony Kłos"]),
    ("S2", "BP", "Termoplast Wielkopolska", "Grzegorz Nowicki", "Katarzyna Wróbel", None, ["Drewlinex Kalisz", "Transbałt", "Hurtownia Spożywcza Grzybek i Wspólnicy"]),
    ("S3", "FT", "Grysbet Opole", "Piotr Wróbel", "Michał Dąbrowski", None, ["Transbałt"]),
    ("S4", "BP", "Zielony Kłos", "Dorota Mróz", "Tomasz Kęsicki", None, ["Velomar Logistics", "Drewlinex Kalisz"]),
    ("S5", "FT", "Velomar Logistics", "Joanna Pawlak", "Grzegorz Nowicki", None, ["Zielony Kłos", "Termoplast Wielkopolska", "Grysbet Opole"]),
    ("S6", "FT", "Drewlinex Kalisz", "Michał Dąbrowski", "Anna Zielińska", "Katarzyna Wróbel", ["Hurtownia Spożywcza Grzybek i Wspólnicy"]),
    ("S1", "BP", "Hurtownia Spożywcza Grzybek i Wspólnicy", "Katarzyna Wróbel", "Piotr Wróbel", "Dorota Mróz", ["Grysbet Opole", "Transbałt"]),
    ("S2", "FT", "Transbałt", "Anna Zielińska", "Michał Dąbrowski", None, ["Velomar Logistics", "Zielony Kłos", "Termoplast Wielkopolska"]),
    ("S3", "BP", "Termoplast Wielkopolska", "Grzegorz Nowicki", "Joanna Pawlak", None, ["Drewlinex Kalisz"]),
    ("S4", "FT", "Grysbet Opole", "Tomasz Kęsicki", "Piotr Wróbel", None, ["Hurtownia Spożywcza Grzybek i Wspólnicy", "Velomar Logistics"]),
    ("S5", "BP", "Zielony Kłos", "Dorota Mróz", "Michał Dąbrowski", None, ["Transbałt", "Drewlinex Kalisz", "Grysbet Opole"]),
    ("S6", "BP", "Velomar Logistics", "Joanna Pawlak", "Tomasz Kęsicki", "Grzegorz Nowicki", ["Zielony Kłos"]),
    ("S5", "FT", "Drewlinex Kalisz", "Michał Dąbrowski", "Dorota Mróz", None, ["Transbałt", "Velomar Logistics", "Zielony Kłos"]),
]
ADRESY = ["ul. Piotrkowska 120 lok. 4, 90-006 Łódź", "al. Jana Pawła II 45/12, 31-864 Kraków", "ul. Słoneczna 7, 45-001 Opole", "pl. Wolności 3 m. 5, 61-738 Poznań", "os. Zielone 14, 62-800 Kalisz", "ul. Portowa 22, 80-560 Gdańsk"]
FAKTORY = {"FT": "Faktoria Testowa S.A.", "BP": "Bank Faktoringowy Przykład S.A."}
SZABLONY = {
"S1": """UMOWA FAKTORINGOWA nr {NR}
zawarta w Warszawie dnia 14.11.2026 r. pomiędzy {F} z siedzibą w Warszawie, zwaną dalej Faktorem, a {K}, {ADRES}, NIP {NIP}, REGON {REGON}, KRS {KRS}, reprezentowaną przez {O1.B} - Prezesa Zarządu oraz {O2.B} - Prokurenta, zwaną dalej Faktorantem.
§ 1. Faktor udziela Faktorantowi limitu finansowania w wysokości 150 000 000 zł. Prowizja faktoringowa wynosi 0,45% wartości brutto faktury, nie mniej niż 2 500 zł miesięcznie. Odsetki naliczane są według stawki WIBOR 1M + 2,30 p.p. za okres finansowania do 90 dni.
§ 2. Umowa obejmuje wierzytelności od odbiorców: {D1} (limit 1 200 000 zł) oraz {D2} (limit 850 000,00 PLN). Opłata za wyjście z umowy wynosi 300 zł za każdego odbiorcę.
\f§ 3. Środki przekazywane będą na rachunek Faktoranta nr {IBAN}.
§ 4. Osobą do kontaktu po stronie Faktoranta jest {O3.M}, tel. {TEL}, e-mail {EMAIL}. Korespondencję do {O1.D} kieruje się na adres siedziby {Kr}. Oświadczenia przedstawicieli {K_D} doręcza się {O2.C}.
§ 5. Umowa zostaje zawarta na okres 12 miesięcy.
W imieniu Faktoranta: {O1.M}, {O2.M}        W imieniu Faktora: {F}""",
"S2": """Oferta nr {NR}
Szanowni Państwo,
w nawiązaniu do rozmowy z {O1.N} z dnia 02.12.2026 r. przedstawiamy ofertę faktoringu dla spółki {K} (NIP {NIP}). Proponujemy limit 4 000 000 zł na okres 24 miesięcy, finansowanie do 90% wartości faktury, prowizję 0,35% i odsetki WIBOR 3M + 1,90 p.p. Opłata przygotowawcza wynosi 0,2% limitu, nie mniej niż 1 000 zł. Kwota 150000000 zł stanowi górną granicę ubezpieczenia należności.
Oferta dotyczy odbiorców: {D1}, {D2} i {D3}. Wiążącą decyzję wydamy po analizie sprawozdania za 2025 r.
Pytania prosimy kierować do opiekuna: {O2.M}, tel. {TEL}, {EMAIL}. Kopię oferty przekażemy także {O1.C}. Uwagi o {O2.Ms} jako opiekunie prosimy zgłaszać na adres {ADRES}.
Z poważaniem
{F}""",
"S3": """ANEKS NR 3 do umowy faktoringowej nr {NR} z dnia 14.11.2026 r.
zawarty pomiędzy {F} a {K}, NIP {NIP}, REGON {REGON14}, reprezentowaną przez {O1.B}.
1. Limit finansowania zwiększa się z 3 000 000 zł do 4 500 000 zł.
2. Do umowy dołącza się odbiorcę {D1} z limitem 600 000 zł i terminem płatności 60 dni.
3. Uzgodnień dokonano z {O2.N}. Strony potwierdzają, że informacje o {O2.Ms} jako osobie upoważnionej są aktualne, a oświadczenia przedstawicieli {K_D} zachowują moc.
4. Aneks wchodzi w życie z dniem 01.12.2026 r.
Podpisy: {O1.M}, {O2.M}""",
"S4": """DECYZJA FAKTORINGOWA nr {NR}
{F} informuje, że po analizie wniosku złożonego przez {O1.B} (PESEL {PESEL}) w imieniu {K} (NIP {NIP}, KRS {KRS}) przyznaje limit faktoringowy w wysokości 2 000 000 zł na okres 12 miesięcy.
Warunki: prowizja 0,50%, odsetki WIBOR 1M + 2,10 p.p., okres finansowania do 60 dni, zabezpieczenie: weksel in blanco wystawiony przez {K} i poręczony przez {O1.B}; oświadczenie zarządu {K_D} o zadłużeniu dołączono do wniosku.
\fDecyzja jest ważna 30 dni od dnia 05.12.2026 r. Odbiorcy zaakceptowani: {D1}, {D2}.
Informację o decyzji przekazano {O1.C} telefonicznie pod numer {TEL}. Kontakt w sprawie decyzji: {O2.M}, {EMAIL}, adres korespondencyjny: {ADRES}.""",
"S5": """Załącznik nr 1 do umowy nr {NR} - lista odbiorców
Faktorant: {K}, NIP {NIP}
Lp. | Nazwa odbiorcy | NIP | Limit | Termin płatności
1 | {D1} | {NIP_D1} | 1 200 000 zł | 60 dni
2 | {D2} | {NIP_D2} | 850 000,00 PLN | 45 dni
3 | {D3} | {NIP_D3} | 150 000 000 zł | 90 dni
Sporządził: {O1.M}, tel. {TEL}. Zatwierdził: {O2.M}. Rachunek do wpłat od odbiorców: {IBAN}.""",
"S6": """Temat: Re: oferta faktoringu - {Kr}
Dzień dobry,
w nawiązaniu do rozmowy z {O1.N} przesyłam dokumenty do analizy: sprawozdanie za 2025 r., zestawienie należności oraz umowę z {D1}. Prosimy o limit około 3 000 000 zł na 90 dni. Obecnie płacimy 0,55% prowizji i WIBOR 1M + 2,80 p.p. w {F}. Proszę przekazać {O2.C}, że odpis KRS {KRS} jest aktualny.
Pozdrawiam
{O3.M}
Dyrektor Finansowy
{K}
{ADRES}
tel. {TEL2}, kom. {TEL}
{EMAIL}
NIP {NIP}""",
}
ZOSTAJE = {
"S1": ["14.11.2026", "150 000 000 zł", "0,45%", "2 500 zł", "WIBOR 1M + 2,30 p.p.", "90 dni", "1 200 000 zł", "850 000,00 PLN", "300 zł", "12 miesięcy"],
"S2": ["02.12.2026", "4 000 000 zł", "24 miesięcy", "90%", "0,35%", "WIBOR 3M + 1,90 p.p.", "0,2%", "1 000 zł", "150000000 zł"],
"S3": ["14.11.2026", "3 000 000 zł", "4 500 000 zł", "600 000 zł", "60 dni", "01.12.2026"],
"S4": ["2 000 000 zł", "12 miesięcy", "0,50%", "WIBOR 1M + 2,10 p.p.", "60 dni", "30 dni", "05.12.2026"],
"S5": ["1 200 000 zł", "850 000,00 PLN", "150 000 000 zł", "60 dni", "45 dni", "90 dni"],
"S6": ["3 000 000 zł", "90 dni", "0,55%", "WIBOR 1M + 2,80 p.p."],
}


def kontrolna(numer: str, wagi: tuple[int, ...], dziesiec_zero: bool = False) -> str:
    wynik = sum(int(c) * wagi[i % len(wagi)] for i, c in enumerate(numer)) % 11
    return str(0 if dziesiec_zero and wynik == 10 else wynik)


def nip(baza: str) -> str:
    wagi = (6, 5, 7, 2, 3, 4, 5, 6, 7)
    while True:
        value = sum(int(c) * wagi[i] for i, c in enumerate(baza)) % 11
        if value < 10:
            return baza + str(value)
        baza = str((int(baza) + 1) % 1_000_000_000).zfill(9)


def regon(baza: str) -> str:
    return baza + kontrolna(baza, (8, 9, 2, 3, 4, 5, 6, 7), True)


def regon14(baza: str) -> str:
    return baza + kontrolna(baza, (2, 4, 8, 5, 0, 9, 7, 3, 6, 1, 2, 4, 8), True)


def pesel(baza: str) -> str:
    return baza + str((10 - sum(int(c) * (1, 3, 7, 9, 1, 3, 7, 9, 1, 3)[i] for i, c in enumerate(baza)) % 10) % 10)


def iban(baza: str) -> str:
    chk = f"{98 - int(baza + '252100') % 97:02d}"
    return "PL" + chk + baza


def dokument(i: int) -> tuple[str, dict]:
    szablon, kod_f, k, o1, o2, o3, d = PRZYDZIAL[i]
    fullname, short = FIRMY[k]
    factor = FAKTORY[kod_f]
    addr = ADRESY[i % len(ADRESY)]
    np = nip(f"11100011{i % 10}")
    rg = regon(f"1234567{i:01d}")
    rg14 = regon14(f"123456789012{i:01d}")
    ps = pesel("9521011234")
    ib_raw = iban("109010140000071219812874")
    ib = " ".join([ib_raw[:4], *[ib_raw[j:j + 4] for j in range(4, len(ib_raw), 4)]])
    nr = f"FT/2026/{i + 1:02d}/0457"
    tel = "450 345 678"
    tel2 = "22 960 40 10"
    email_person = o3 or o2
    email = f"{email_person[0].lower()}.{email_person.split()[-1].lower().replace('ł','l').replace('ó','o').replace('ą','a').replace('ę','e').replace('ń','n').replace('ś','s').replace('ź','z').replace('ż','z')}@{short.lower().replace('ł','l').replace('ó','o').replace('ą','a').replace('ę','e').replace('ń','n').replace('ś','s').replace('ź','z').replace('ż','z').replace(' ','-')}.example"
    formy = {name: forms for name, forms in OSOBY.items()}
    vals = {
        "NR": nr, "F": factor, "K": fullname, "Kr": short, "K_D": "Grysbetu" if k == "Grysbet Opole" else fullname,
        "ADRES": addr, "NIP": np, "REGON": rg, "REGON14": rg14, "KRS": "0000000019", "IBAN": ib,
        "TEL": tel, "TEL2": tel2, "EMAIL": email, "PESEL": ps,
        "D1": FIRMY[d[0]][0], "D2": FIRMY[d[1]][0] if len(d) > 1 else "", "D3": FIRMY[d[2]][0] if len(d) > 2 else "",
        "NIP_D1": nip("11100022" + str((i + 1) % 10)), "NIP_D2": nip("11100033" + str((i + 2) % 10)), "NIP_D3": nip("11100044" + str((i + 3) % 10)),
    }
    for ix, person in enumerate((o1, o2, o3), 1):
        if person:
            for suffix, pos in zip(("M", "D", "C", "B", "N", "Ms"), range(6)):
                vals[f"O{ix}.{suffix}"] = formy[person][pos]
    text = SZABLONY[szablon]
    for key, value in vals.items():
        text = text.replace("{" + key + "}", value)
    text = text.replace("{D3}", "")
    # Do typowania używamy wyłącznie wartości rzeczywiście wstawionych do szablonu.
    zniknie = []
    typowane = [(nr, "numer"), (fullname, "firma"), (short, "firma"), (addr, "adres"), (np, "nip"), (rg, "regon"), (rg14, "regon"), ("0000000019", "krs"), (ib, "rachunek"), (tel, "telefon"), (tel2, "telefon"), (email, "email"), (ps, "pesel")]
    typowane += [(FIRMY[x][0], "firma") for x in d]
    typowane += [(nip("11100022" + str((i + 1) % 10)), "nip"), (nip("11100033" + str((i + 2) % 10)), "nip"), (nip("11100044" + str((i + 3) % 10)), "nip")]
    for person in (o1, o2, o3):
        if person:
            typowane.extend((form, "osoba") for form in formy[person])
    if k == "Grysbet Opole":
        typowane.append(("Grysbetu", "firma"))
        text = text.replace("Grysbetu", "Grysbetu")
    for value, typ in typowane:
        if value and value in text and not any(x["napis"] == value for x in zniknie):
            zniknie.append({"napis": value, "typ": typ})
    keep = ZOSTAJE[szablon] + ([factor] if factor in text else [])
    tricky = []
    if k == "Grysbet Opole":
        tricky.append({"napis": "Grysbetu", "typ": "firma"})
    if o1 == "Piotr Wróbel" or o2 == "Piotr Wróbel":
        for value in formy["Piotr Wróbel"]:
            if value in text:
                tricky.append({"napis": value, "typ": "osoba"})
    if o1 == "Michał Dąbrowski" or o2 == "Michał Dąbrowski" or o3 == "Michał Dąbrowski":
        if "Michale Dąbrowskim" in text:
            tricky.append({"napis": "Michale Dąbrowskim", "typ": "osoba"})
    if o1 == "Dorota Mróz" or o2 == "Dorota Mróz":
        if "Dorocie Mróz" in text:
            tricky.append({"napis": "Dorocie Mróz", "typ": "osoba"})
    data = {"zachowaj": keep, "znika": zniknie, "zostaje": keep, "trudne": tricky}
    return text + "\n", data


def generuj() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    for i, (_, _, k, *_rest) in enumerate(PRZYDZIAL):
        rodzaj = "lista" if i == 12 else ["umowa", "oferta", "aneks", "decyzja", "lista", "mail"][i % 6]
        text, metadata = dokument(i)
        stem = f"{i + 1:02d}-{rodzaj}"
        if i == 12:
            text = text.replace("Lp. | Nazwa odbiorcy | NIP | Limit | Termin płatności", "Lp.    Nazwa odbiorcy    NIP    Limit    Termin płatności")
            text = text.replace(" | ", "    ")
        (DOCS / f"{stem}.txt").write_text(text, encoding="utf-8")
        (DOCS / f"{stem}.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    generuj()
