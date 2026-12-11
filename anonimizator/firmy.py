"""Regułowe wykrywanie nazw firm po formie prawnej."""

import re

from .odmiana import nazwa_bez_formy_prawnej, rdzenie_osoby, wzorzec_osoby

FORMY_PRAWNE = [
    "Sp. z o.o.", "sp. z o.o.", "SP. Z O.O.", "Spółka z o.o.", "S.A.", "SA",
    "Sp. k.", "sp. k.", "Sp.k.", "Sp. j.", "sp. j.", "Sp.j.", "Sp. p.",
    "S.K.A.", "spółka z ograniczoną odpowiedzialnością",
    "SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ", "spółka akcyjna",
    "spółka komandytowa", "spółka jawna", "GmbH", "B.V.", "S.R.L.", "Ltd", "LLC",
    "AB", "AG", "Oy", "A/S", "AS", "s.r.o.", "a.s.", "Kft.", "Ltd.", "Inc.", "S.p.A.", "SAS", "SARL", "N.V.", "NV", "Sp. z o.o. sp. k.", "sp. z o.o. sp.k.",
]
PREFIKSY_FIRMY = ["Spółdzielnia", "Przedsiębiorstwo", "Zakład", "Zakłady", "Hurtownia", "PPHU", "P.P.H.U.", "PHU", "FHU", "PPH", "Firma"]
STOP_FIRMY = {"Faktor", "Faktorant", "Klient", "Odbiorca", "Odbiorcy", "Spółka", "Strony", "Umowa", "Aneks", "Załącznik", "Decyzja", "Oferta", "W", "Z", "Do", "Od", "Dla", "Przez"}
OGOLNE_FIRMY = {"Hurtownia", "Przedsiębiorstwo", "Zakład", "Zakłady", "Spółdzielnia", "Firma", "Grupa", "Bank", "Polska", "Polski", "Polskie", "Centrum", "Biuro", "Agencja", "Fabryka", "Spółka"}

_word = r"[A-ZĄĆĘŁŃÓŚŹŻ0-9][\wĄĆĘŁŃÓŚŹŻąćęłńóśźż0-9]*(?:-[A-ZĄĆĘŁŃÓŚŹŻ0-9][\wĄĆĘŁŃÓŚŹŻąćęłńóśźż0-9]*)*"
_forms = "|".join(re.escape(form) for form in sorted(FORMY_PRAWNE, key=len, reverse=True))
_pattern = re.compile(rf"(?<!\w)({_word}(?:(?: (?:(?i:i|oraz|&|-)) {_word}| {_word})){{0,5}}) ((?i:{_forms}))(?!\w)", re.UNICODE)
_prefixes = "|".join(re.escape(value) for value in PREFIKSY_FIRMY)
_prefix_pattern = re.compile(rf"(?<!\w)((?i:{_prefixes})(?: {_word}){{1,5}})(?!\w)", re.UNICODE)


def wykryj(tekst: str, zachowaj: list[str] | None = None) -> list[dict]:
    keep = [value.casefold() for value in (zachowaj or [])]
    result = []
    for match in _pattern.finditer(tekst):
        name, form = match.group(1), match.group(2)
        words = re.findall(_word, name)
        if not words:
            continue
        if words[0].casefold() in {item.casefold() for item in STOP_FIRMY}:
            # Słowo etykiety, jeśli stoi na początku, nie jest częścią nazwy.
            stripped = re.sub(rf"(?i)^{re.escape(words[0])} ", "", name, count=1)
            if not stripped:
                continue
            name = stripped
        full = f"{name} {form}"
        start, end = match.start(), match.end()
        overlap = next(((m.start(), m.end()) for value in zachowaj or [] if value for m in re.finditer(re.escape(value), tekst, re.IGNORECASE) if m.start() < end and m.end() > start), None)
        if overlap:
            prefix = tekst[start:overlap[0]].strip()
            if not re.search(rf"(?i)(?:^|\s)(?:{_forms})$", prefix):
                continue
            full = prefix
        elif any(value == full.casefold() or full.casefold() in value for value in keep):
            continue
        core = rdzen_pierwszego_wyrazu(full)
        core_hits_keep = bool(core and any(
            hit.start() < protected.end() and hit.end() > protected.start()
            for value in zachowaj or [] if value
            for protected in re.finditer(re.escape(value), tekst, re.IGNORECASE)
            for hit in core[1].finditer(tekst)
        ))
        result.append({"tekst": full, "typ": "firma", "zrodlo": "firmy", "bez_rdzenia": core_hits_keep})
    for match in _prefix_pattern.finditer(tekst):
        name = match.group(1)
        if re.fullmatch(r"(?i)FIRMA \d+", name):
            continue
        if any(value == name.casefold() or name.casefold() in value for value in keep):
            continue
        if any(re.search(re.escape(value), name, re.IGNORECASE) for value in zachowaj or [] if value):
            continue
        core = rdzen_pierwszego_wyrazu(name)
        core_hits_keep = bool(core and any(
            hit.start() < protected.end() and hit.end() > protected.start()
            for value in zachowaj or [] if value
            for protected in re.finditer(re.escape(value), tekst, re.IGNORECASE)
            for hit in core[1].finditer(tekst)
        ))
        result.append({"tekst": name, "typ": "firma", "zrodlo": "firmy", "bez_rdzenia": core_hits_keep})
    return result


def alias(napis: str) -> str:
    return nazwa_bez_formy_prawnej(napis)


def rdzen_pierwszego_wyrazu(napis: str) -> tuple[str, re.Pattern] | None:
    short = alias(napis)
    words = short.split()
    if not words:
        return None
    first = words[0]
    letters = sum(char.isalpha() for char in first)
    if letters < 5 or first.casefold() in {item.casefold() for item in OGOLNE_FIRMY}:
        return None
    roots = rdzenie_osoby(first)
    pattern = wzorzec_osoby(first)
    if not roots or pattern is None:
        return None
    pattern = re.compile(pattern.pattern, pattern.flags | re.IGNORECASE)
    return roots[0].casefold(), pattern
