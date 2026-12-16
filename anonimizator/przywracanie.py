"""Przywracanie oryginałów na podstawie śladu anonimizacji."""

import re
from dataclasses import dataclass

from .odmiana import rdzenie_osoby
from .osoby import _listed_names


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
    odmiana: dict | None = None


def _forma_podstawowa(oryginaly: list[str]) -> str:
    listed_names = _listed_names()
    kandydaci = [
        oryginal
        for oryginal in oryginaly
        if any(word.casefold() in listed_names for word in re.findall(r"[^\W\d_]+", oryginal, re.UNICODE))
    ]
    if kandydaci:
        return min(enumerate(kandydaci), key=lambda item: (len(item[1]), item[0]))[1]
    return oryginaly[0]


def _poprawna_forma(forma: str, podstawowa: str) -> bool:
    oczyszczona = forma.strip()
    if len(oczyszczona.split()) != len(podstawowa.split()):
        return False
    if [root.casefold() for root in rdzenie_osoby(oczyszczona)] != [
        root.casefold() for root in rdzenie_osoby(podstawowa)
    ]:
        return False
    return not any(char.isdigit() or char in "[]⟦⟧" for char in oczyszczona)


def _zdanie(tekst: str, start: int, end: int) -> tuple[int, int]:
    poczatki = [tekst.rfind(separator, 0, start) for separator in ".!?\n"]
    lewy = max(poczatki) + 1
    konce = [indeks for separator in ".!?\n" if (indeks := tekst.find(separator, end)) != -1]
    prawy = min(konce) + 1 if konce else len(tekst)
    return lewy, prawy


def przywroc(tekst: str, slad: list[dict], odmiana=None) -> WynikPrzywrocenia:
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
            if token.startswith("[OSOBA "):
                zamiany[token] = _forma_podstawowa(oryginaly)
            else:
                zamiany[token] = oryginaly[0]
        elif len({" ".join(oryginal.split()) for oryginal in oryginaly}) == 1:
            zamiany[token] = oryginaly[0]
        else:
            niejednoznaczne_set.add(token)
            niejednoznaczne.append(token)

    wzorzec = re.compile("|".join(re.escape(token) for token in sorted(zamiany, key=len, reverse=True))) if zamiany else None
    wystapienia = 0
    liczniki = {"zapytania": 0, "zmienione": 0, "odrzucone": 0} if odmiana is not None else None

    if wzorzec is None:
        wynik = tekst
    elif odmiana is None:
        def podmien(match: re.Match) -> str:
            nonlocal wystapienia
            wystapienia += 1
            return zamiany[match.group()]

        wynik = wzorzec.sub(podmien, tekst)
    else:
        matches = list(wzorzec.finditer(tekst))
        wyniki = []
        ostatni = 0
        for match in matches:
            token = match.group()
            forma_podstawowa = zamiany[token]
            forma = forma_podstawowa
            if token.startswith("[OSOBA "):
                lewy, prawy = _zdanie(tekst, match.start(), match.end())
                fragment = tekst[lewy:prawy]

                def kontekst(kontekst_match: re.Match) -> str:
                    if kontekst_match.start() == match.start() - lewy:
                        return "⟦X⟧"
                    return zamiany.get(kontekst_match.group(), kontekst_match.group())

                zdanie = wzorzec.sub(kontekst, fragment).strip()
                liczniki["zapytania"] += 1
                proponowana = odmiana.forma(zdanie, forma_podstawowa)
                if _poprawna_forma(proponowana, forma_podstawowa):
                    forma = proponowana.strip()
                    if forma != forma_podstawowa:
                        liczniki["zmienione"] += 1
                else:
                    liczniki["odrzucone"] += 1
            wyniki.append(tekst[ostatni:match.start()])
            wyniki.append(forma)
            ostatni = match.end()
            wystapienia += 1
        wyniki.append(tekst[ostatni:])
        wynik = "".join(wyniki)

    return WynikPrzywrocenia(
        wynik,
        [token for token in tokeny if token in zamiany],
        wystapienia,
        niejednoznaczne,
        nieznane,
        liczniki,
    )
