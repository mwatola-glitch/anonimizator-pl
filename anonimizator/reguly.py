"""Wykrywanie identyfikatorów regułami z kontrolą sum."""

import re
from dataclasses import dataclass

from . import chronione


KW = re.compile(r"(?<![A-Z0-9])[A-Z]{2}\d[A-Z]/\d{8}/\d(?!\d)")


@dataclass(frozen=True)
class Kandydat:
    start: int
    koniec: int
    tekst: str
    typ: str


def _cyfry(s: str) -> str:
    return re.sub(r"\D", "", s)


def _nip_ok(d: str) -> bool:
    return len(d) == 10 and sum(int(c) * w for c, w in zip(d[:9], (6, 5, 7, 2, 3, 4, 5, 6, 7))) % 11 == int(d[-1])


def _regon_ok(d: str) -> bool:
    if len(d) == 9:
        w = (8, 9, 2, 3, 4, 5, 6, 7)
    elif len(d) == 14:
        w = (2, 4, 8, 5, 0, 9, 7, 3, 6, 1, 2, 4, 8)
    else:
        return False
    check = sum(int(c) * weight for c, weight in zip(d[:-1], w)) % 11
    return int(d[-1]) == (0 if check == 10 else check)


def _pesel_ok(d: str) -> bool:
    return len(d) == 11 and (10 - sum(int(c) * w for c, w in zip(d[:10], (1, 3, 7, 9, 1, 3, 7, 9, 1, 3))) % 10) % 10 == int(d[-1])


def _iban_ok(s: str) -> bool:
    d = _cyfry(s)
    if len(d) != 26:
        return False
    return int(d[2:] + "2521" + d[:2]) % 97 == 1


def _etykieta(tekst: str, pozycja: int, nazwa: str) -> bool:
    begin = max(0, pozycja - 15)
    before = tekst[begin:pozycja]
    for match in re.finditer(rf"(?i)\b{re.escape(nazwa)}\b", before):
        # Wstawiony token nie jest etykietą, także gdy okno 15 znaków tnie token.
        start, end = begin + match.start(), begin + match.end()
        if start > 0 and tekst[start - 1] == "[" and end < len(tekst) and tekst[end] == "]":
            continue
        return True
    return False


def _regon_iban_kandydaci(tekst: str) -> list[Kandydat]:
    out = []
    nip_sep = r"(?:(?:[ -]|-[ \t]*\r?\n[ \t]*)(?=\d))?"
    for m in re.finditer(rf"(?<!\d)(?:PL\s*)?(?:\d{nip_sep}){{10}}(?!\d)", tekst, re.IGNORECASE):
        raw = m.group()
        digits = _cyfry(raw)
        if raw.count("\n") <= 1 and (_nip_ok(digits) or _etykieta(tekst, m.start(), "NIP")):
            out.append(Kandydat(m.start(), m.end(), raw, "nip"))
    for m in re.finditer(r"(?<!\d)\d{11}(?!\d)", tekst):
        if _pesel_ok(m.group()) or _etykieta(tekst, m.start(), "PESEL"):
            out.append(Kandydat(m.start(), m.end(), m.group(), "pesel"))
    for m in re.finditer(r"(?<!\d)\d{9}(?!\d)|(?<!\d)\d{14}(?!\d)", tekst):
        if _regon_ok(m.group()) or _etykieta(tekst, m.start(), "REGON"):
            out.append(Kandydat(m.start(), m.end(), m.group(), "regon"))
    for m in re.finditer(r"(?<!\d)(?:PL\s*)?(?:\d(?:(?:[ ]|[ ]*\r?\n[ ]*)(?=\d))?){26}(?!\d)", tekst, re.IGNORECASE):
        raw = m.group()
        if raw.count("\n") <= 1 and _iban_ok(raw):
            out.append(Kandydat(m.start(), m.end(), raw, "rachunek"))
    for m in re.finditer(r"(?<!\d)\d{10}(?!\d)", tekst):
        label = re.search(r"(?i)\bKRS\b\s*$", tekst[max(0, m.start() - 15):m.start()])
        # Numery KRS mają 10 cyfr z zerami na początku; od ok. 2022 r. zaczynają się od 0001 (pomiar 12.12.2026:
        # 3 takie numery bez etykiety zostały w wynikach samych reguł). NIP nie zaczyna się od 000.
        if label or m.group().startswith("000"):
            start = max(0, m.start() - 15) + label.start() if label else m.start()
            out.append(Kandydat(start, m.end(), tekst[start:m.end()], "krs"))
    ue = "AT BE BG CY CZ DE DK EE EL ES FI FR HR HU IE IT LT LU LV MT NL PT RO SE SI SK"
    # Kody krajów UE bez PL (PL obsługuje reguła NIP); 8-12 znaków z co najmniej 8 cyframi: założenie projektu z 10.12.2026.
    for m in re.finditer(rf"(?<!\w)(?:{ue.replace(' ', '|')})(?=[0-9A-Z]{{8,12}}\b)(?=[0-9A-Z]*\d{{8}})[0-9A-Z]{{8,12}}(?!\w)", tekst, re.IGNORECASE):
        out.append(Kandydat(m.start(), m.end(), m.group(), "nip"))
    return out


def _telefony(tekst: str) -> list[Kandydat]:
    out = []
    groups = r"(?:\d{3}[ -]?\d{3}[ -]?\d{3}|\d{2}[ -]?\d{3}[ -]?\d{2}[ -]?\d{2}|\d{9})"
    groups = rf"(?:0{groups}|{groups})"
    number_pattern = re.compile(rf"(?<!\d)({groups})(?!\d)")
    labels = re.compile(r"(?i)\b(?:tel\.?|telefon\w*|kom\.?|komórka|fax|kontakt\w*)\b")
    money = re.compile(chronione.KWOTA, re.IGNORECASE)
    for m in number_pattern.finditer(tekst):
        start, end = m.start(1), m.end(1)
        if any(start < protected.end() and end > protected.start() for protected in money.finditer(tekst)):
            continue
        before = tekst[max(0, start - 30):start]
        prefix = re.search(r"(?i)(?:\+48|0048)\s*$", before)
        number_label = re.search(r"(?i)\b(?:nr\.?|numer(?:em)?)\s*$", before)
        has_label = bool(labels.search(before))
        if len(_cyfry(m.group(1))) == 10 and not has_label:
            continue
        if prefix:
            start = max(0, start - 30) + prefix.start()
        elif not has_label and not number_label:
            continue
        out.append(Kandydat(start, end, tekst[start:end], "telefon"))
    area_codes = (
        "12 13 14 15 16 17 18 22 23 24 25 29 32 33 34 41 42 43 44 46 48 52 54 55 56 "
        "58 59 61 62 63 65 67 68 71 74 75 76 77 81 82 83 84 85 86 87 89 91 94 95"
    )
    unlabelled = re.compile(
        rf"(?<![\d,.])(?:{area_codes.replace(' ', '|')})[ ]\d{{3}}[ ]\d{{2}}[ ]\d{{2}}"
        r"(?!\d|[,.]\d| \d)"
    )
    out.extend(Kandydat(m.start(), m.end(), m.group(), "telefon") for m in unlabelled.finditer(tekst))
    return out


def _adresy(tekst: str) -> list[Kandydat]:
    out = []
    miejscowosc = r"[A-ZŁŚŻŹĆŃÓĘĄ][\wŁŚŻŹĆŃÓĘĄłśżźćńóęą-]*(?:[ \t]+[A-ZŁŚŻŹĆŃÓĘĄ][\wŁŚŻŹĆŃÓĘĄłśżźćńóęą-]*)*"
    # Miękki łącznik (U+00AD) w kodzie pocztowym z tekstu PDF (pomiar 12.12.2026, odpis KRS).
    zip_city = re.compile(rf"(?<!\d)\d{{2}}[-\u00ad]\d{{3}}[ \t]+{miejscowosc}")
    for m in zip_city.finditer(tekst):
        begin = m.start()
        # Układ odpisu KRS: „ul. Lipowa, nr 38, 61-807 Miasto” (numer domu po przecinku).
        prefixes = list(re.finditer(r"(?i)\b(?:ul\.|al\.|pl\.|os\.|ulica|aleja)[ \t]+[^,;\n]+,(?:[ \t]*nr[ \t]+\d+[A-Za-z]?(?:/\d+[A-Za-z]?)?,)?[ \t]*$", tekst[:begin]))
        if prefixes:
            start = prefixes[-1].start()
            out.append(Kandydat(start, m.end(), tekst[start:m.end()], "adres"))
        else:
            out.append(Kandydat(m.start(), m.end(), m.group(), "adres"))
    street_word = r"(?:\d+|[A-ZŁŚŻŹĆŃÓĘĄ][\wŁŚŻŹĆŃÓĘĄłśżźćńóęą-]*)"
    no_zip = re.compile(
        rf"(?<!\w)(?i:ul\.|al\.|pl\.|os\.|ulica|aleja)[ \t]+"
        rf"{street_word}(?:[ \t]+{street_word}){{0,3}}"
        r"[ \t]+\d+[A-Za-z]?(?:/\d+[A-Za-z]?)?"
        r"(?:[ \t]+(?:lok\.|m\.|lokal)[ \t]+\d+[A-Za-z]?)?(?!\w)"
    )
    out.extend(Kandydat(m.start(), m.end(), m.group(), "adres") for m in no_zip.finditer(tekst))
    return out


def _inne(tekst: str) -> list[Kandydat]:
    out = [Kandydat(m.start(), m.end(), m.group(), "kw") for m in KW.finditer(tekst)]
    for m in re.finditer(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", tekst):
        out.append(Kandydat(m.start(), m.end(), m.group(), "email"))
    # Numer po „nr” albo „numer”: co najmniej 4 znaki, cyfra oraz litera, „/” albo „-” (założenie projektu z 10.12.2026).
    for m in re.finditer(r"(?i)\b(?:nr|numer)\s+([A-Z0-9][A-Z0-9/-]{3,})\b", tekst):
        token = m.group(1)
        if re.search(r"\d", token) and re.search(r"[/\-A-Z]", token, re.IGNORECASE):
            out.append(Kandydat(m.start(1), m.end(1), token, "numer"))
    for m in re.finditer(
        r"(?<![\w/-])([A-ZĄĆĘŁŃÓŚŹŻ0-9]+(?:[/-][A-ZĄĆĘŁŃÓŚŹŻ0-9]+){2,})(?![\w/-])", tekst
    ):
        groups = re.split(r"[/-]", m.group(1))
        # Grupa literowa może mieć 1-2 cyfry po literach (np. „U1”, pomiar 12.12.2026).
        letters = [group for group in groups if re.fullmatch(r"[A-ZĄĆĘŁŃÓŚŹŻ]{1,5}\d{0,2}", group)]
        digits = [group for group in groups if group.isdigit()]
        if letters and len(digits) >= 2 and sum(len(group) for group in digits) >= 6:
            out.append(Kandydat(m.start(1), m.end(1), m.group(1), "numer"))
    for m in re.finditer(
        r"(?<!\w)[IVXLCDM]{1,6}[ \t]+[A-Z][A-Za-z]{0,3}[ \t]+\d{1,6}/\d{2,4}(?!\w)",
        tekst,
    ):
        out.append(Kandydat(m.start(), m.end(), m.group(), "numer"))
    return out


def wykryj(tekst: str) -> list[Kandydat]:
    out = _regon_iban_kandydaci(tekst) + _telefony(tekst) + _adresy(tekst) + _inne(tekst)
    return sorted(out, key=lambda x: (x.start, -(x.koniec - x.start)))
