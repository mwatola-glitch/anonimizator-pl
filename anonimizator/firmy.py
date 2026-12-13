"""Regułowe wykrywanie nazw firm po formie prawnej."""

import re
from functools import lru_cache
from pathlib import Path

from .odmiana import (
    FORMY_PRAWNE, ODSTEP_RAW, jest_terminem_umownym, nazwa_bez_formy_prawnej, rdzenie_osoby,
    wzorzec_form_prawnych, wzorzec_osoby,
)

PREFIKSY_FIRMY = ["Spółdzielnia", "Przedsiębiorstwo", "Zakład", "Zakłady", "Hurtownia", "PPHU", "P.P.H.U.", "PHU", "FHU", "PPH", "Firma"]
STOP_FIRMY = {"Faktor", "Faktorant", "Klient", "Odbiorca", "Odbiorcy", "Spółka", "Strony", "Umowa", "Aneks", "Załącznik", "Decyzja", "Oferta", "Nie", "Tak", "W", "Z", "Do", "Od", "Dla", "Przez"}
OGOLNE_FIRMY = {"Hurtownia", "Przedsiębiorstwo", "Zakład", "Zakłady", "Spółdzielnia", "Firma", "Grupa", "Bank", "Polska", "Polski", "Polskie", "Centrum", "Biuro", "Agencja", "Fabryka", "Spółka"}

_letters = r"[A-ZĄĆĘŁŃÓŚŹŻ0-9][\wĄĆĘŁŃÓŚŹŻąćęłńóśźż0-9]*(?:-[A-ZĄĆĘŁŃÓŚŹŻ0-9][\wĄĆĘŁŃÓŚŹŻąćęłńóśźż0-9]*)*"
_quotes = r'[„”"“]?'
_word = rf'(?:\()?{_quotes}{_letters}{_quotes}(?:\))?'
_lower_mixed = r"[a-ząćęłńóśźż][\wĄĆĘŁŃÓŚŹŻąćęłńóśźż0-9-]*[A-ZĄĆĘŁŃÓŚŹŻ][\wĄĆĘŁŃÓŚŹŻąćęłńóśźż0-9-]*"
_first_word = rf'(?:\()?{_quotes}(?!\d+(?![\w-]))(?:[A-ZĄĆĘŁŃÓŚŹŻ]\.|{_letters}|{_lower_mixed}){_quotes}(?:\))?'
_forms = wzorzec_form_prawnych(" ")
_forms_raw = wzorzec_form_prawnych(ODSTEP_RAW)
_granica = r"[^\W_]"
_INSTYTUCJE = Path(__file__).resolve().parents[1] / "dane" / "instytucje.txt"
_POCZATEK_URZEDOWEJ = re.compile(
    r"(?i)^(?:gmin\w*|miast\w*|powiat\w*|województw\w*|urząd\w*|urzęd\w*|sąd\w*|skarb\w*)\b"
)
_SLOWA_INSTYTUCJONALNE = re.compile(r"(?i)^(?:bank|faktoring|factoring|leasing)")
_SLOWA_ADRESOWE = re.compile(r"(?i)^(?:ust\.|nr|pkt|lit\.|poz\.|str\.|www|załącznik\w*|\d+)$")


@lru_cache(maxsize=1)
def _nazwy_instytucji() -> tuple[str, ...]:
    return tuple(" ".join(value.casefold().split()) for value in _INSTYTUCJE.read_text(encoding="utf-8").splitlines() if value.strip())


def jest_instytucja(napis: str) -> bool:
    core = " ".join(alias(napis).casefold().split())
    if any(core == name or core.startswith(name + " ") for name in _nazwy_instytucji()):
        return True
    words = re.findall(_letters, napis)
    if any(_SLOWA_INSTYTUCJONALNE.match(word) for word in words):
        return True
    # Skróty biur informacji gospodarczej i kredytowej (KRD BIG, BIK, ERIF): pomiar 13.12.2026, „KRD BIG S.A.” w 2 z 40
    # prawdziwych dokumentów; dłuższy kandydat z tym rdzeniem był zamieniany, a bramka zatrzymywała dokument.
    return bool(
        re.search(r"(?i)rejestr\w*.*(?:długów|sądow)", napis)
        or re.search(r"(?i)biur\w*.*informacj", napis)
        or re.search(r"(?<!\w)(?:KRD|BIG|BIK|ERIF)(?!\w)", napis)
    )


def jest_urzedem(napis: str) -> bool:
    # Urząd także w środku nazwy („Pomorski Urząd Wojewódzki”): pomiar 13.12.2026, 1 z 40 dokumentów.
    return bool(_POCZATEK_URZEDOWEJ.match(napis.lstrip()) or re.search(r"(?i)(?<!\w)urz(?:ąd|ędu|ędem|ędzie|ędowi)(?!\w)", napis))


def adres_bez_nazwy(napis: str) -> bool:
    words = re.findall(r"[^\W\d_]+(?:\.[^\W\d_]+)*\.?|\d+", napis, re.UNICODE)
    return not any(not _SLOWA_ADRESOWE.fullmatch(word) for word in words)


def _wzorzec_firmy(odstep: str, formy: str) -> re.Pattern:
    between = odstep
    if odstep == ODSTEP_RAW:
        between = r"(?:[^\S\r\n\f\v]+|[^\S\r\n\f\v]*\r?\n[^\S\r\n\f\v]*(?!\d+(?![\w-])))"
    return re.compile(
        rf"(?<!{_granica})({_first_word}(?:{between}(?:(?i:i|oraz|&|-){between})?{_word}){{0,5}}?)"
        rf"{odstep}(?i:{formy})(?!{_granica})"
    )


_pattern = _wzorzec_firmy(" ", _forms)
_pattern_raw = _wzorzec_firmy(ODSTEP_RAW, _forms_raw)
_prefixes = "|".join(re.escape(value) for value in PREFIKSY_FIRMY)
_prefix_pattern = re.compile(rf"(?<!\w)((?i:{_prefixes})(?: {_word}){{1,5}})(?!\w)", re.UNICODE)
_bank_pattern = re.compile(
    r"(?<!\w)(?i:Bank|Banku|Bankiem)[ \t]+"
    r"(?i:Sp[oó][łl]dzielcz(?:y|ego|ym))[ \t]+(?i:w)[ \t]+"
    r"([A-ZĄĆĘŁŃÓŚŹŻ][\wĄĆĘŁŃÓŚŹŻąćęłńóśźż-]*"
    r"(?:[ \t]+[A-ZĄĆĘŁŃÓŚŹŻ][\wĄĆĘŁŃÓŚŹŻąćęłńóśźż-]*)?)(?!\w)"
)
_family_foundation_pattern = re.compile(
    r"(?<!\w)(?i:Fundacj(?:a|i|ę|ą)[ \t]+Rodzinn(?:a|ej|ą))[ \t]+"
    r"([A-ZĄĆĘŁŃÓŚŹŻ][\wĄĆĘŁŃÓŚŹŻąćęłńóśźż-]*"
    r"(?:[ \t]+[A-ZĄĆĘŁŃÓŚŹŻ][\wĄĆĘŁŃÓŚŹŻąćęłńóśźż-]*){0,2})(?!\w)"
)
_rozstrzelony = re.compile(r"(?<!\S)(?:\S{1,2} ){5,}\S{1,2}(?!\S)")
_niewyrozniajace = {item.casefold() for item in OGOLNE_FIRMY | STOP_FIRMY}
_niewyrozniajace.update(word.strip(".").casefold() for form in FORMY_PRAWNE for word in form.split())


def wykryj(tekst: str, zachowaj: list[str] | None = None, *, raw: bool = False) -> list[dict]:
    keep = [value.casefold() for value in (zachowaj or [])]
    result = []
    pattern, forms, separator = (_pattern_raw, _forms_raw, ODSTEP_RAW) if raw else (_pattern, _forms, " ")
    for match in pattern.finditer(tekst):
        name = match.group(1)
        words = re.findall(_letters, name)
        start, end = match.span()
        if not words:
            continue
        stop_words = {item.casefold() for item in STOP_FIRMY}
        while name:
            first = re.match(_letters, name)
            if first is None:
                break
            word = first.group()
            if (
                word.casefold() not in stop_words
                and not jest_terminem_umownym(word)
            ) or _SLOWA_INSTYTUCJONALNE.match(word):
                break
            # Początkowa etykieta lub termin umowny nie jest częścią nazwy.
            label = re.match(rf"{re.escape(word)}{separator}", name, re.IGNORECASE)
            if label is None:
                name = ""
                break
            start += label.end()
            name = name[label.end():]
        if not name or not re.search(_letters, name):
            continue
        if words[0].casefold() in stop_words:
            row_numbers = re.match(rf"(?:\d+{separator})+", name)
            if row_numbers:
                start += row_numbers.end()
                name = name[row_numbers.end():]
            if name.isdecimal():
                continue
        full = tekst[start:end]
        overlap = next(((m.start(), m.end()) for value in zachowaj or [] if value for m in re.finditer(re.escape(value), tekst, re.IGNORECASE) if m.start() < end and m.end() > start), None)
        if overlap:
            prefix = tekst[start:overlap[0]].strip()
            if not re.search(rf"(?i)(?:^|\s)(?:{forms})$", prefix):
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
    for match in (() if raw else _prefix_pattern.finditer(tekst)):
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
    for match in (() if raw else _bank_pattern.finditer(tekst)):
        value = match.group()
        result.append({"tekst": value, "typ": "firma", "zrodlo": "firmy"})
    if not raw:
        from . import osoby

        for match in _family_foundation_pattern.finditer(tekst):
            words = match.group(1).split()
            if words and osoby._is_name_form(words[0]):
                continue
            result.append({"tekst": match.group(), "typ": "firma", "zrodlo": "firmy"})
        result.extend(_marki_przed_osoba(tekst, zachowaj))
    return result


def _marki_przed_osoba(tekst: str, zachowaj: list[str] | None = None) -> list[dict]:
    from . import osoby

    excluded = (
        {word.casefold() for word in STOP_FIRMY}
        | {word.casefold() for word in osoby._ROLES}
        | {word.casefold() for word in osoby._TITLES}
        | {"pan", "pana", "pani", "panią", "panem", "panu", "panie", "państwa", "p."}
    )
    prefix_pattern = re.compile(
        r'\s*(?:(?:\d+[.)]?|[-*•])\s*)?('
        r'[„”"“]?[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]+(?:-[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]+)*[„”"“]?'
        r'(?:[ \t]+[„”"“]?[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]+(?:-[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]+)*[„”"“]?){0,3})[ \t]*$'
    )
    result = []
    kept = [value.casefold() for value in (zachowaj or [])]
    people = osoby.wykryj(tekst, zachowaj)
    person_spans = [
        (match.start(), match.end())
        for person in people
        for match in re.finditer(re.escape(person["tekst"]), tekst, re.IGNORECASE)
    ]
    for person in people:
        if len(re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", person["tekst"], re.UNICODE)) < 2:
            continue
        name_pattern = re.compile(re.escape(person["tekst"]), re.IGNORECASE)
        for match in name_pattern.finditer(tekst):
            line_start = tekst.rfind("\n", 0, match.start()) + 1
            prefix = tekst[line_start:match.start()]
            parsed = prefix_pattern.fullmatch(prefix)
            if not parsed:
                continue
            brand_start = line_start + parsed.start(1)
            brand_end = line_start + parsed.end(1)
            if any(start < brand_end and end > brand_start for start, end in person_spans):
                continue
            brand = parsed.group(1).strip()
            words = re.findall(r"[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]+(?:-[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]+)*", brand)
            quoted = any(char in brand for char in '„”"“')
            if not 1 <= len(words) <= 4 or not (quoted or any(word[0].isupper() for word in words)):
                continue
            if any(
                word.casefold() in excluded or jest_terminem_umownym(word)
                or re.search(r"(?i)(?:ł|ła|ło|li|ły|uje|ują|je)$", word)
                for word in words
            ):
                continue
            if any(value == brand.casefold() or brand.casefold() in value for value in kept):
                continue
            result.append({"tekst": brand, "typ": "firma", "zrodlo": "firmy"})
    return result


def alias(napis: str) -> str:
    return nazwa_bez_formy_prawnej(napis)


def wzorzec_zamiany(napis: str, flags: int = re.IGNORECASE) -> re.Pattern:
    literal = r"(?:-(?: |\r?\n)?)".join(re.escape(part) for part in napis.split("-"))
    suffix = (
        r"(?:-(?: |\r?\n)?(?-i:[A-ZĄĆĘŁŃÓŚŹŻ])[\wĄĆĘŁŃÓŚŹŻąćęłńóśźż0-9]*)?"
        if napis and napis[-1].isalnum()
        else ""
    )
    return re.compile(rf"(?<!{_granica}){literal}{suffix}(?!{_granica})", flags)


def wzorce_wierszy(napis: str) -> list[tuple[str, re.Pattern]]:
    result = []
    for wiersz in alias(napis).splitlines():
        wiersz = wiersz.strip()
        if any(
            sum(char.isalpha() for char in word) >= 4
            and word.strip(".").casefold() not in _niewyrozniajace
            for word in wiersz.split()
        ):
            words = re.findall(_letters, wiersz)
            pattern = r"[„”\"“]?" + r"[„”\"“]?[ \t]+[„”\"“]?".join(
                re.escape(word) for word in words
            ) + r"[„”\"“]?"
            result.append((wiersz, re.compile(pattern)))
    return result


def alias_zwinięty(napis: str) -> str:
    return re.sub(r"\s+", "", alias(napis)).casefold()


def rozstrzelone_podejrzane(tekst: str, aliases: list[str] | None = None) -> list[re.Match]:
    collapsed_aliases = [value for value in aliases or [] if len(value) >= 5]
    forms = [
        re.sub(r"\s+", "", value).casefold()
        for value in FORMY_PRAWNE
        if "." in value
    ]
    result = []
    for match in _rozstrzelony.finditer(tekst):
        collapsed = re.sub(r"\s", "", match.group()).casefold()
        if any(form in collapsed for form in forms) or any(
            value in collapsed for value in collapsed_aliases
        ):
            result.append(match)
    return result


def wzorce_rdzenia_i_wierszy(kandydat: dict) -> list[tuple[str, re.Pattern]]:
    napis = kandydat["tekst"]
    result = wzorce_wierszy(napis) if kandydat.get("raw") else []
    if not kandydat.get("bez_rdzenia") and (core := rdzen_pierwszego_wyrazu(napis)):
        result.append(core)
    return result


def wzorce_zamian(kandydat: dict) -> list[tuple[str, re.Pattern]]:
    napis = kandydat["tekst"]
    short = alias(napis)
    return [
        (value, wzorzec_zamiany(value))
        for value in dict.fromkeys((napis, alias(napis)))
        if value and (sum(char.isalpha() for char in value) >= 3 or (value == napis and short != napis))
    ] + wzorce_rdzenia_i_wierszy(kandydat)


def rdzen_pierwszego_wyrazu(napis: str) -> tuple[str, re.Pattern] | None:
    short = alias(napis)
    words = short.split()
    if not words:
        return None
    first = words[0]
    if jest_terminem_umownym(first):
        return None
    letters = sum(char.isalpha() for char in first)
    if letters < 5 or first.casefold() in {item.casefold() for item in OGOLNE_FIRMY}:
        return None
    roots = rdzenie_osoby(first)
    pattern = wzorzec_osoby(first, _granica)
    if not roots or pattern is None:
        return None
    pattern = re.compile(pattern.pattern, pattern.flags | re.IGNORECASE)
    return roots[0].casefold(), pattern
