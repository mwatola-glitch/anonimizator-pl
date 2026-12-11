"""Kontrola pozostałych danych i zachowania chronionych zakresów."""

import re

from . import chronione, reguly
from .odmiana import wzorce_rdzeni_osoby


def zakresy_chronione(tekst: str, zachowaj: list[str] | None = None):
    return chronione.zakresy_chronione(tekst, zachowaj)


def wartosci_chronione(tekst: str, zachowaj: list[str] | None = None) -> list[str]:
    return [wartosc for _, _, wartosc in zakresy_chronione(tekst, zachowaj)]


def powody_regul(teksty: list[str], zachowaj: list[str]) -> list[str]:
    powody = []
    for page_no, tekst in enumerate(teksty, 1):
        preserved = []
        for keep in zachowaj:
            if keep:
                preserved.extend((m.start(), m.end()) for m in re.finditer(re.escape(keep), tekst, re.IGNORECASE))
        for item in reguly.wykryj(tekst):
            if not any(item.start < end and item.koniec > start for start, end in preserved):
                powody.append(f"regula {item.typ.upper()}, strona {page_no}")
    return powody


def powody_rdzeni(teksty: list[str], osoby: list[str]) -> list[str]:
    powody = []
    for page_no, tekst in enumerate(teksty, 1):
        for name in osoby:
            if any(pattern.search(tekst) for pattern in wzorce_rdzeni_osoby(name)):
                powody.append(f"rdzen, strona {page_no}")
    return powody


def powody_znalezisk(znaleziska: list[dict]) -> list[str]:
    powody = []
    for candidate in znaleziska:
        source = candidate.get("zrodlo", "model")
        if source == "naprawa":
            source = "model"
        if source not in {"regula", "firmy", "osoby", "rdzen", "model", "chronione"}:
            source = "model"
        powody.append(f"{source}, strona {candidate.get('strona', 1)}")
    return powody


def jest_zamiennikiem(tekst: str) -> bool:
    return bool(re.fullmatch(r"\[(?:OSOBA \d+|FIRMA \d+|NIP|PESEL|REGON|KRS|RACHUNEK|TELEFON|EMAIL|ADRES|NUMER)\]", tekst))
