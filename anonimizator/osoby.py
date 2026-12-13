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
_TABLE_SEPARATOR = re.compile(r"\t|;| {2,}")
_SPACED_HYPHEN_NAME = re.compile(
    rf"(?=(?<!\w)(({_TOKEN})(?: ({_TOKEN}))? ({_TOKEN}) - ({_TOKEN}))(?!\w))"
)
# _ROLES to zbiór form wyrazów; iteracja po napisie dawała pojedyncze litery (odbiór rundy 15).
_ROLE_WORDS = set(_ROLES)
_SPOJNIKI = {"lub", "oraz", "albo", "ale", "czy", "przez", "dla", "bez", "pod", "nad", "przy", "przed", "za"}
_INSTYTUCJA = re.compile(r"(?i)^(?:Sąd|Sądu|Sądem|Sądzie|Sądowi|Urząd|Urzędu|Urzędem|Urzędzie|Urzędowi)$")

# Pomiar 13.12.2026: wyrazy używane w dokumencie jako zwykłe słowa nie mogą
# powodować szkód przez uznanie ich za część osoby.
_WYRAZY_NIEOSOBOWE = {
    "lub", "albo", "oraz", "and", "or", "the", "of", "nie", "tak",
    "inny", "inna", "inne", "innej", "innego", "innemu", "innym", "innymi", "innych",
    "powód", "powoda", "powodowi", "powodem", "powodzie", "powodu",
    "powódka", "powódki", "powódce", "powódkę", "powódką",
    "pozwany", "pozwanego", "pozwanemu", "pozwanym", "pozwani", "pozwanych", "pozwanymi",
    "pozwana", "pozwanej", "pozwaną", "pozwane", "pozwanym", "pozwanymi",
    "notariusz", "notariusza", "notariuszowi", "notariuszem", "notariuszu", "notariusze",
    "notariuszy", "notariuszom", "notariuszami",
    "beneficjent", "beneficjenta", "beneficjentowi", "beneficjentem", "beneficjencie",
    "beneficjenci", "beneficjentów", "beneficjentom", "beneficjentami",
    # Runda 19, pomiar 13.12.2026: nagłówek „DATA WYMAGALNOŚCI”, „Rola”/„rolę” i „Israel Terrorists” jako osoba.
    "data", "daty", "dacie", "datę", "datą", "dat", "datom", "datami", "datach",
    "rola", "roli", "rolę", "rolą", "role", "ról", "rolom", "rolami", "rolach",
    "terrorists",
}
_WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*", re.UNICODE)
_EMAIL_OR_URL = re.compile(
    r"(?i)[\w.+%-]+@(?:\r?\n)?[\w.-]+(?:\r?\n[\w.-]+)*\.[a-z]{2,}|(?:https?://|www\.)\S+",  # łamanie po „@”: zestaw trudny 1, dok. 10
    re.UNICODE,
)


def _male_slowa_dokumentu(teksty: list[str]) -> set[str]:
    lower = set()
    for tekst in teksty:
        excluded = [(match.start(), match.end()) for match in _EMAIL_OR_URL.finditer(tekst)]
        for match in _WORD.finditer(tekst):
            if match.group().islower() and not any(
                start <= match.start() < end for start, end in excluded
            ):
                lower.add(match.group().casefold())
    return lower


def dopuszczalny_kandydat(tekst: str, lowercase_words: set[str], *, jawny: bool = False) -> bool:
    words = [match.group().casefold() for match in _WORD.finditer(tekst)]
    if any(word in _WYRAZY_NIEOSOBOWE for word in words):
        return False
    return jawny or not any(len(word) >= 2 and word in lowercase_words for word in words)


@lru_cache(maxsize=1)
def _roots() -> set[str]:
    names = _DATA.read_text(encoding="utf-8").splitlines()
    return {root.casefold() for name in names for root in rdzenie_osoby(name)}


@lru_cache(maxsize=1)
def _listed_names() -> set[str]:
    return {name.casefold() for name in _DATA.read_text(encoding="utf-8").splitlines()}


def _is_name_form(word: str) -> bool:
    parts = word.split("-")
    if len(parts) != 1:
        return False
    if any(root.casefold() in _roots() for root in rdzenie_osoby(word)):
        return True
    endings = (("owi", ""), ("em", ""), ("a", ""), ("ce", "ka"), ("dze", "ga"), ("sze", "cha"))
    for ending, replacement in endings:
        if word.casefold().endswith(ending):
            base = word[:-len(ending)] + replacement
            if base.casefold() in _listed_names():
                return True
    return False


def _capitalized(word: str) -> bool:
    if "-" in word:
        parts = word.split("-")
        return all(_capitalized(part) for part in parts) and len({part.isupper() for part in parts}) == 1
    return bool(word) and word[0].isupper() and (word.isupper() or word[1:].islower())


def _table_people(tekst: str) -> list[tuple[int, int]]:
    candidates = []
    header = None
    last_end = 0
    for row_match in re.finditer(r"[^\r\n]+", tekst):
        if re.search(r"\r?\n[ \t]*\r?\n", tekst[last_end:row_match.start()]):
            header = None
        last_end = row_match.end()
        row = row_match.group()
        separators = list(_TABLE_SEPARATOR.finditer(row))
        cells = []
        start = 0
        for separator in separators:
            cells.append((start, separator.start(), row[start:separator.start()]))
            start = separator.end()
        cells.append((start, len(row), row[start:]))
        split_signature = tuple(
            "tab" if separator.group() == "\t"
            else "semicolon" if separator.group() == ";"
            else "spaces"
            for separator in separators
        )
        normalized = [value.strip().casefold() for _, _, value in cells]
        if "nazwisko" in normalized and any(value in {"imię", "imiona"} for value in normalized):
            header = (len(cells), normalized.index("nazwisko"), next(
                index for index, value in enumerate(normalized) if value in {"imię", "imiona"}
            ), split_signature)
            continue
        if not row.strip():
            header = None
            continue
        if header is not None:
            cell_count, surname_index, name_index, header_split = header
            if len(cells) == cell_count and split_signature == header_split:
                for index in (surname_index, name_index):
                    cell_start, cell_end, value = cells[index]
                    stripped = value.strip()
                    if (
                        sum(char.isalpha() for char in stripped) >= 2
                        and not bramka._TOKEN_ZAMIANY.search(stripped)
                        and not re.fullmatch(r"\*+", stripped)
                    ):
                        offset = len(value) - len(value.lstrip())
                        candidates.append((row_match.start() + cell_start + offset,
                                           row_match.start() + cell_start + offset + len(stripped)))
                continue
            header = None
        for index, (cell_start, _cell_end, value) in enumerate(cells[:-1]):
            surname = value.strip()
            if (
                not surname or not _capitalized(surname) or not re.fullmatch(_TOKEN, surname)
                or surname.casefold() in _LEGAL or jest_terminem_umownym(surname)
                or _is_name_form(surname)
            ):
                continue
            next_start, _next_end, next_value = cells[index + 1]
            names = next_value.strip().split()
            if not 1 <= len(names) <= 2 or not all(_is_name_form(name) for name in names):
                continue
            surname_offset = len(value) - len(value.lstrip())
            name_offset = len(next_value) - len(next_value.lstrip())
            row_start = row_match.start()
            candidates.extend((
                (row_start + cell_start + surname_offset, row_start + cell_start + surname_offset + len(surname)),
                (row_start + next_start + name_offset, row_start + next_start + name_offset + len(next_value.strip())),
            ))
    return candidates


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

    candidates.extend(_table_people(tekst))

    for match in _PAIR.finditer(tekst):
        first, middle = match.group(2), match.group(3)
        last = match.group(5)
        # W tekście wersalikami spójnik bywa formą imienia („LUB” od Luba); nazwa sądu albo urzędu nie jest nazwiskiem
        # (zestaw trudny 2 po rundzie 17: „LUB SĄD OKRĘGOWY”).
        if not _is_name_form(first) or first.casefold() in _SPOJNIKI:
            continue
        if middle and not _is_name_form(middle):
            excluded = {item.casefold() for item in _TITLES} | _ROLE_WORDS
            if (
                _capitalized(middle)
                and middle.casefold() not in _LEGAL | _STOP | excluded
                and middle.casefold() not in keep
                and not jest_terminem_umownym(middle)
                and not _INSTYTUCJA.match(middle)
            ):
                name = f"{first} {middle}"
                if not any(name.casefold() == value or name.casefold() in value for value in keep):
                    candidates.append((match.start(2), match.end(3)))
            continue
        if last.casefold() in _LEGAL or last.casefold() in _STOP or last.casefold() in keep or _INSTYTUCJA.match(last):
            continue
        name = match.group(1)
        if any(name.casefold() == value or name.casefold() in value for value in keep):
            continue
        candidates.append((match.start(1), match.end(1)))

    for match in _SPACED_HYPHEN_NAME.finditer(tekst):
        first, middle, surname, second = match.group(2), match.group(3), match.group(4), match.group(5)
        if not _is_name_form(first) or (middle and not _is_name_form(middle)):
            continue
        if (
            not _capitalized(surname) or not _capitalized(second)
            or surname.isupper() != second.isupper()
        ):
            continue
        excluded = {item.casefold() for item in _TITLES} | {item.casefold() for item in _ROLE_WORDS}
        if (second.casefold() in excluded or jest_terminem_umownym(second)
                or second.casefold() in _LEGAL or second.casefold() in keep):
            continue
        full_name = match.group(1)
        if any(full_name.casefold() == value or full_name.casefold() in value for value in keep):
            continue
        candidates.append((match.start(1), match.end(1)))

    candidates = [
        (start, end) for start, end in candidates
        if not jest_terminem_umownym(tekst[start:end])
    ]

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
