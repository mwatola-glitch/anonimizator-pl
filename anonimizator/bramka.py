"""Kontrola pozostałych danych i zachowania chronionych zakresów."""

import re

from . import chronione, firmy, reguly
from .odmiana import FORMY_PRAWNE, jest_terminem_umownym, wzorce_rdzeni_osoby

_TOKEN_ZAMIANY = re.compile(
    r"\[(?:OSOBA \d+|FIRMA \d+|NIP|PESEL|REGON|KRS|KW|RACHUNEK|TELEFON|EMAIL|ADRES|NUMER)\]"
)
_TYPY_CYFROWE = {"nip", "pesel", "regon", "krs", "rachunek", "telefon"}


def zakresy_chronione(tekst: str, zachowaj: list[str] | None = None):
    return chronione.zakresy_chronione(tekst, zachowaj)


def wartosci_chronione(tekst: str, zachowaj: list[str] | None = None) -> list[str]:
    return [wartosc for _, _, wartosc in zakresy_chronione(tekst, zachowaj)]


def powody_regul(teksty: list[str], zachowaj: list[str]) -> list[str]:
    powody = []
    for page_no, tekst in enumerate(teksty, 1):
        protected = chronione.zakresy_chronione(tekst, zachowaj)
        for item in reguly.wykryj(tekst):
            if item.typ in _TYPY_CYFROWE and chronione.przecina(item.start, item.koniec, protected):
                continue
            if item.typ not in _TYPY_CYFROWE and any(start <= item.start and item.koniec <= end for start, end, _ in protected):
                continue
            powody.append(f"regula {item.typ.upper()}, strona {page_no}")
    return powody


def powody_rdzeni(teksty: list[str], osoby: list[str]) -> list[str]:
    powody = []
    for page_no, tekst in enumerate(teksty, 1):
        for name in osoby:
            for pattern in wzorce_rdzeni_osoby(name):
                match = pattern.search(tekst)
                if match and not jest_terminem_umownym(match.group()):
                    powody.append(f"rdzen, strona {page_no}")
                    break
    return powody


def powody_firm_raw(teksty: list[str], kandydaci: list[dict]) -> list[str]:
    patterns = [pattern for candidate in kandydaci for _, pattern in firmy.wzorce_rdzenia_i_wierszy(candidate)]
    # Wystąpienie pisane samymi małymi literami nie jest śladem firmy: rozlewanie zamian go nie obejmuje (runda 18, Z3),
    # a rdzeń nagłówka typu „PODSTAWA” trafiał w „na podstawie” i zatrzymywał dokument (pomiar 13.12.2026, 2 z 40).
    return [
        f"firma -raw, strona {page_no}"
        for page_no, tekst in enumerate(teksty, 1)
        if any(match.group() != match.group().lower() for pattern in patterns for match in pattern.finditer(tekst))
    ]


def powody_rozstrzelonych(teksty: list[str], kandydaci: list[dict]) -> list[str]:
    reasons = []
    for page_no, tekst in enumerate(teksty, 1):
        aliases = [
            firmy.alias_zwinięty(candidate["tekst"])
            for candidate in kandydaci
            if candidate.get("strona", 1) == page_no
            and candidate.get("typ") in {"firma", "osoba"}
        ]
        if firmy.rozstrzelone_podejrzane(tekst, aliases):
            reasons.append(f"napis rozstrzelony, strona {page_no}")
    return reasons


def powody_usun(teksty: list[str], wartosci: list[str]) -> list[str]:
    from . import osoby

    reasons = []
    patterns = []
    for value in wartosci:
        if not value:
            continue
        patterns.append(re.compile(re.escape(value), re.IGNORECASE))
        first = re.match(r"[^\W\d_]+(?:-[^\W\d_]+)*", value, re.UNICODE)
        if not first or not osoby._is_name_form(first.group()):
            alias = firmy.alias(value)
            if sum(char.isalpha() for char in alias) >= 3:
                patterns.append(firmy.wzorzec_zamiany(alias, flags=re.IGNORECASE))
    for page_no, tekst in enumerate(teksty, 1):
        if any(pattern.search(tekst) for pattern in patterns):
            reasons.append(f"usun, strona {page_no}")
    return reasons


def powody_znalezisk(znaleziska: list[dict]) -> list[str]:
    form_words = {
        word.replace(".", "").casefold()
        for forma in FORMY_PRAWNE
        for word in forma.split()
    }
    form_words.add("spółka")
    form_word_pattern = re.compile(r"[^\W\d_]+(?:\.[^\W\d_]+)*\.?", re.UNICODE)
    powody = []
    for candidate in znaleziska:
        value = _TOKEN_ZAMIANY.sub("", candidate.get("tekst", ""))
        value = re.sub(r"\[\d{1,3}\]", "", value)
        value = re.sub(r"(?i)\b(?:www|http|https|pl|com|eu|net|org)\b", "", value)
        value = form_word_pattern.sub(
            lambda match: "" if match.group().replace(".", "").casefold() in form_words else match.group(),
            value,
        )
        if not any(char.isalpha() or char.isdigit() for char in value):
            continue
        source = candidate.get("zrodlo", "model")
        if source == "naprawa":
            source = "model"
        if source not in {"regula", "firmy", "osoby", "rdzen", "model", "chronione"}:
            source = "model"
        powody.append(f"{source}, strona {candidate.get('strona', 1)}")
    return powody


def jest_zamiennikiem(tekst: str) -> bool:
    return bool(_TOKEN_ZAMIANY.fullmatch(tekst))
