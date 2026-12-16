"""Przywracanie oryginałów na podstawie śladu anonimizacji."""

import re
from dataclasses import dataclass


_TOKEN_NUMEROWANY = re.compile(r"^\[(OSOBA|FIRMA) \d+\]$")
_TOKENY_WSPOLNE = (
    "[NIP]",
    "[PESEL]",
    "[REGON]",
    "[KRS]",
    "[KW]",
    "[RACHUNEK]",
    "[TELEFON]",
    "[EMAIL]",
    "[ADRES]",
    "[NUMER]",
)
_WZORZEC_TOKENU = re.compile(
    r"\[(?:OSOBA|FIRMA) \d+\]|"
    r"\[(?:NIP|PESEL|REGON|KRS|KW|RACHUNEK|TELEFON|EMAIL|ADRES|NUMER)\]"
)


@dataclass
class WynikPrzywrocenia:
    tekst: str
    tokeny: list[str]
    wystapienia: int
    niejednoznaczne: list[str]
    nieznane: list[str]


def przywroc(tekst: str, slad: list[dict]) -> WynikPrzywrocenia:
    """Przywróć rozpoznane tokeny, pozostawiając niejednoznaczne i nieznane."""
    wpisy: dict[str, list[str]] = {}
    for wpis in slad:
        token = wpis["zamiennik"]
        if _TOKEN_NUMEROWANY.fullmatch(token) or token in _TOKENY_WSPOLNE:
            wpisy.setdefault(token, []).append(wpis["oryginal"])

    zamiany: dict[str, str] = {}
    niejednoznaczne_set: set[str] = set()
    nieznane_set: set[str] = set()
    tokeny: list[str] = []
    niejednoznaczne: list[str] = []
    nieznane: list[str] = []

    for match in _WZORZEC_TOKENU.finditer(tekst):
        token = match.group()
        if token not in tokeny and token in wpisy:
            tokeny.append(token)
        if token in zamiany or token in niejednoznaczne_set or token in nieznane_set:
            continue
        oryginaly = wpisy.get(token)
        if not oryginaly:
            nieznane_set.add(token)
            nieznane.append(token)
        elif _TOKEN_NUMEROWANY.fullmatch(token):
            zamiany[token] = oryginaly[0]
        elif len({" ".join(oryginal.split()) for oryginal in oryginaly}) == 1:
            zamiany[token] = oryginaly[0]
        else:
            niejednoznaczne_set.add(token)
            niejednoznaczne.append(token)

    wzorzec = re.compile("|".join(re.escape(token) for token in sorted(zamiany, key=len, reverse=True))) if zamiany else None
    wystapienia = 0

    def podmien(match: re.Match) -> str:
        nonlocal wystapienia
        wystapienia += 1
        return zamiany[match.group()]

    wynik = wzorzec.sub(podmien, tekst) if wzorzec else tekst
    return WynikPrzywrocenia(wynik, [token for token in tokeny if token in zamiany], wystapienia, niejednoznaczne, nieznane)
