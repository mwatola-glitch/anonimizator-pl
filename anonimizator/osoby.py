"""Regułowe wykrywanie osób z listy imion PESEL."""

from functools import lru_cache
from pathlib import Path
import re

from . import bramka, firmy
from .odmiana import FORMY_PRAWNE, jest_terminem_umownym, rdzenie_osoby, wzorzec_osoby

_DATA = Path(__file__).resolve().parents[1] / "dane" / "imiona.txt"
_PART = r"(?:[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+|[A-ZĄĆĘŁŃÓŚŹŻ]{2,})"
_TOKEN = rf"{_PART}(?:-{_PART})*"
_INITIAL = r"[A-ZĄĆĘŁŃÓŚŹŻ]\."
_PAIR = re.compile(
    rf"(?=(?<!\w)(({_TOKEN})(?: ({_TOKEN}))?(?: ({_INITIAL}))? ({_TOKEN})(?!\w)))"
)
# "p." liczy się jako zwrot tylko jako samodzielny wyraz: nie po kropce i nie przed kolejnym "p."
# (skrót "p.p." albo "p. p." przy stawkach; przypadek z 10.12.2026, test 39).
_HONORIFIC = re.compile(r"(?i)(?<!\w)(?:Państwa|Panią|Panem|Panu|Panie|Pana|Pani|Pan|(?<![\w.])(?<!p\. )p\.(?![ ]*p\.))[ ]+")
_TITLES = {"Prezes", "Prezesie", "Prezesa", "Dyrektor", "Dyrektorze", "Dyrektora", "Mecenas", "Mecenasie", "Doktor", "Doktorze", "Profesor", "Profesorze", "Kierownik", "Kierowniku", "Inżynier", "Inżynierze"}
_LEGAL = {item.casefold() for item in firmy.FORMY_PRAWNE}
_STOP = {item.casefold() for item in firmy.STOP_FIRMY}
_TOKEN_RE = re.compile(_TOKEN)
_FIELD_LABEL = re.compile(
    r"(?i)(?<!\w)(?:Nazwisko[ \t]*/[ \t]*Nazwa[ \t]+lub[ \t]+firma|"
    r"Imię[ \t]+i[ \t]+nazwisko|Nazwisko[ \t]+i[ \t]+imię|Nazwisko|Imiona?|Imię)"
    r"(?:[ \t]+\d+)?[ \t]*:?[ \t]*(?:-[ \t]*)?"
)
_FIELD_NEXT_LABEL = re.compile(
    r"(?i)(?:Nazwisko[ \t]*/[ \t]*Nazwa[ \t]+lub[ \t]+firma|"
    r"Imię[ \t]+i[ \t]+nazwisko|Nazwisko[ \t]+i[ \t]+imię|Nazwisko|Imiona?|Imię)"
    r"(?:[ \t]+\d+)?[ \t]*:?"
)
_ROLES = {
    form.casefold()
    for role in (
        ("wspólnik", "wspólnika", "wspólnikowi", "wspólnikiem"),
        ("komplementariusz", "komplementariusza", "komplementariuszowi", "komplementariuszem"),
        ("komandytariusz", "komandytariusza", "komandytariuszowi", "komandytariuszem"),
        ("prokurent", "prokurenta", "prokurentowi", "prokurentem"),
        ("pełnomocnik", "pełnomocnika", "pełnomocnikowi", "pełnomocnikiem"),
        ("likwidator", "likwidatora", "likwidatorowi", "likwidatorem"),
    )
    for form in role
}
_ROLE_BEFORE_NAME = re.compile(rf"(?i)(?<!\w)({_TOKEN})[ \t]+({_TOKEN})(?!\w)")
_LEGAL = {item.casefold() for item in FORMY_PRAWNE}
_POLE_LABELS = {
    "nip", "regon", "pesel", "krs", "adres", "data", "funkcja", "telefon",
    "e-mail", "email", "podpis", "stanowisko", "nr", "numer", "firma",
    "nazwa", "siedziba", "imię", "imiona", "nazwisko",
}


@lru_cache(maxsize=1)
def _roots() -> set[str]:
    names = _DATA.read_text(encoding="utf-8").splitlines()
    return {root.casefold() for name in names for root in rdzenie_osoby(name)}


def _is_name_form(word: str) -> bool:
    parts = word.split("-")
    return len(parts) == 1 and any(root.casefold() in _roots() for root in rdzenie_osoby(word))


def _overlap_longest(candidates: list[tuple[int, int]]) -> list[tuple[int, int]]:
    selected = []
    group = []
    group_end = -1
    for start, end in sorted(candidates):
        if group and start >= group_end:
            selected.append(min(group, key=lambda span: (-(span[1] - span[0]), span[0])))
            group = []
        group.append((start, end))
        group_end = max(group_end, end)
    if group:
        selected.append(min(group, key=lambda span: (-(span[1] - span[0]), span[0])))
    return selected


def wykryj(tekst: str, zachowaj: list[str] | None = None) -> list[dict]:
    keep = [value.casefold() for value in (zachowaj or [])]
    candidates: list[tuple[int, int]] = []

    for match in _PAIR.finditer(tekst):
        first, middle = match.group(2), match.group(3)
        last = match.group(5)
        if not _is_name_form(first):
            continue
        if middle and not _is_name_form(middle):
            continue
        if last.casefold() in _LEGAL or last.casefold() in _STOP or last.casefold() in keep:
            continue
        name = match.group(1)
        if any(name.casefold() == value or name.casefold() in value for value in keep):
            continue
        candidates.append((match.start(1), match.end(1)))

    for match in _ROLE_BEFORE_NAME.finditer(tekst):
        role, word = match.group(1), match.group(2)
        if role.casefold() not in _ROLES:
            continue
        if (
            jest_terminem_umownym(word)
            or word.casefold() in _LEGAL
            or _is_name_form(word)
            or (word.isupper() and len(word) < 4)
            or any(word.casefold() == value or word.casefold() in value for value in keep)
            or wzorzec_osoby(word) is None
        ):
            continue
        candidates.append((match.start(2), match.end(2)))

    for match in _HONORIFIC.finditer(tekst):
        cursor = match.end()
        words = []
        ends = []
        for _ in range(3):
            token = _TOKEN_RE.match(tekst, cursor)
            if not token:
                break
            words.append(token.group())
            ends.append(token.end())
            cursor = token.end()
            if cursor >= len(tekst) or tekst[cursor] != " ":
                break
            cursor += 1
        if not words or words[0].casefold() in {item.casefold() for item in _TITLES}:
            continue
        for end in ends:
            name = tekst[match.end():end]
            if any(name.casefold() == value or name.casefold() in value for value in keep):
                continue
            candidates.append((match.end(), end))

    for label in _FIELD_LABEL.finditer(tekst):
        start = label.end()
        next_label = _FIELD_NEXT_LABEL.search(tekst, start)
        line_end = re.search(r"\r?\n", tekst[start:])
        spaces = re.search(r" {2,}", tekst[start:])
        limits = [
            position for position in (
                next_label.start() if next_label else None,
                start + line_end.start() if line_end else None,
                start + spaces.start() if spaces else None,
            ) if position is not None
        ]
        end = min(limits) if limits else len(tekst)
        while end > start and tekst[end - 1].isspace():
            end -= 1
        while start < end and tekst[start].isspace():
            start += 1
        value = tekst[start:end]
        if (
            not value
            or not value[0].isalpha()
            or bramka._TOKEN_ZAMIANY.search(value)
            or value.casefold() in _POLE_LABELS
            or sum(char.isalpha() for char in value) < 2
        ):
            continue
        # Forma prawna jako osobny wyraz, nie podnapis: „TRZASKA” zawiera „as” (odbiór rundy 11).
        if any(re.search(rf"(?<!\w){re.escape(form)}(?!\w)", value, re.IGNORECASE) for form in firmy.FORMY_PRAWNE):
            continue
        if not any(value.casefold() == keep_value or value.casefold() in keep_value for keep_value in keep):
            candidates.append((start, end))

    result = []
    for start, end in _overlap_longest(candidates):
        result.append({"tekst": tekst[start:end], "typ": "osoba", "zrodlo": "osoby"})
    return result
