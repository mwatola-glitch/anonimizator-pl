"""Budowanie dopasowań odmiany zgodnie z listą końcówek projektu."""

import re

# Lista końcówek i minimalna długość rdzenia (3 znaki) to założenia projektu z 10.12.2026; testy utrwalają ich działanie.
KONCOWKI = ["iego", "iemu", "owie", "ami", "ach", "ego", "emu", "owi", "iej", "ich", "imi", "ymi", "em", "om", "ie", "ej", "im", "ym", "ów", "a", "y", "i", "e", "ę", "ą", "o", "u"]
FORMY_PRAWNE = ["Sp. z o.o.", "sp. z o.o.", "SP. Z O.O.", "Spółka z o.o.", "S.A.", "SA", "Sp. k.", "sp. k.", "Sp.k.", "Sp. j.", "sp. j.", "Sp.j.", "Sp. p.", "S.K.A.", "spółka z ograniczoną odpowiedzialnością", "SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ", "spółka akcyjna", "spółka komandytowa", "spółka jawna", "GmbH", "B.V.", "S.R.L.", "Ltd", "LLC", "AB", "AG", "Oy", "A/S", "AS", "s.r.o.", "a.s.", "Kft.", "Ltd.", "Inc.", "S.p.A.", "SAS", "SARL", "N.V.", "NV", "Sp. z o.o. sp. k.", "sp. z o.o. sp.k."]
FORMY_PRAWNE += ["SpA", "S.p.A", "Srl", "S.r.l.", "d.o.o.", "d.o.o", "SE", "Kft"]
FORMY_PRAWNE += ["S.à r.l. et Cie, S.C.A.", "S.A R.L. ET CIE, S.C.A.", "S.à r.l.", "S.A R.L.", "S.C.A.", "Limited"]
TERMINY_UMOWNE = {
    "Umowa", "Klient", "Faktor", "Faktorant", "Faktoring", "Odbiorca", "Zarząd",
    "Prezes", "Wiceprezes", "Członek", "Członkiem", "Prokurent", "Imię", "Imienia",
    "Imieniem", "Nazwa", "Nazwisko", "Strona", "Operator", "Zastawca", "Zastawnik",
    "Wystawca", "Remitent", "Przekazujący", "Przekazany", "Kredytobiorca", "Dłużnik",
    "Wierzyciel", "Bank", "Spółka",
    "Powód", "Pozwany", "Pozwana", "Wnioskodawca", "Uczestnik", "Zamawiający",
    "Wykonawca", "Podwykonawca", "Kontrahent", "Najemca", "Wynajmujący",
    "Zleceniodawca", "Zleceniobiorca", "Pożyczkodawca", "Pożyczkobiorca",
    "Poręczyciel", "Leasingodawca", "Leasingobiorca", "Sprzedawca", "Kupujący",
    "Nabywca", "Dostawca", "Rada", "Nadzorcza", "Zgromadzenie", "Walne",
    "Przewodniczący", "Wiceprzewodniczący", "Sekretarz",
    # Termin zdefiniowany w umowach: pomiar 13.12.2026, „Instytucja” w formach 15 razy jako firma w 5 z 40 dokumentów.
    "Instytucja",
}
SKROTY_INSTYTUCJI = {"ZUS", "US", "NBP", "KNF", "OWU", "OWUF", "BIK", "BIG", "KRD", "GUS", "UOKiK", "CEIDG"}
ODSTEP_RAW = r"(?:[^\S\r\n\f\v]+|[^\S\r\n\f\v]*\r?\n[^\S\r\n\f\v]*)"


def wzorzec_form_prawnych(odstep: str) -> str:
    return "|".join(
        odstep.join(map(re.escape, forma.split()))
        for forma in sorted(FORMY_PRAWNE, key=len, reverse=True)
    )


def rdzen(wyraz: str) -> str | None:
    if wyraz.isupper():
        wyraz = wyraz[0] + wyraz[1:].lower()
    if len(wyraz) <= 2 or not wyraz[0].isupper():
        return None
    for koncowka in KONCOWKI:
        if wyraz.endswith(koncowka) and len(wyraz) - len(koncowka) >= 3:
            return wyraz[:-len(koncowka)]
    return wyraz if len(wyraz) >= 3 else None


def rdzenie_wyrazu(wyraz: str) -> list[str]:
    if "-" in wyraz:
        result = []
        for part in wyraz.split("-"):
            result.extend(rdzenie_wyrazu(part))
        return result
    roots = []
    root = rdzen(wyraz)
    if root:
        roots.append(root)
    if len(wyraz) > 3 and wyraz[-2:] in ("el", "ek", "eł", "ec", "eń"):
        moved = wyraz[:-2] + wyraz[-1]
        if len(moved) >= 3 and moved not in roots:
            roots.append(moved)
    return roots


def jest_terminem_umownym(fragment: str) -> bool:
    words = re.findall(r"[^\W\d_]+", fragment, re.UNICODE)
    if not words:
        return False
    term_roots = {
        root
        for term in TERMINY_UMOWNE
        for root in rdzenie_wyrazu(term[0].upper() + term[1:].lower())
    }
    for word in words:
        normalized = word[0].upper() + word[1:].lower()
        if normalized.casefold() in {item.casefold() for item in SKROTY_INSTYTUCJI}:
            continue
        if not term_roots.intersection(rdzenie_wyrazu(normalized)):
            return False
    return True


def rdzenie_osoby(napis: str) -> list[str]:
    result = []
    for word in re.findall(r"[^\W\d_]+", napis, re.UNICODE):
        roots = rdzenie_wyrazu(word)
        root = roots[-1] if roots else ""
        if word.endswith(("e", "ie")) and root:
            reverse = {"l": "ł", "c": "t", "rz": "r", "dz": "d"}
            for ending in ("rz", "dz", "l", "c"):
                if root.endswith(ending):
                    root = root[:-len(ending)] + reverse[ending]
                    break
        result.append(root)
    return [root for root in result if root]


def wzorzec_osoby(napis: str, znak_graniczny: str = r"\w") -> re.Pattern | None:
    words = re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", napis, re.UNICODE)
    groups = [[rdzenie_wyrazu(part) for part in word.split("-")] for word in words]
    if not any(any(parts) for parts in groups):
        return None
    ending = "(?:" + "|".join(map(re.escape, KONCOWKI)) + ")?"
    words = []
    alternations = {"ł": "l", "t": "c", "r": "rz", "d": "dz", "k": "c", "g": "dz"}
    for parts in groups:
        part_patterns = []
        for roots in parts:
            alternatives = []
            for root in roots:
                normalized = root[0] + root[1:].lower() if root.isupper() else root
                alternatives.append(re.escape(normalized) + ending)
                if normalized and normalized[-1] in alternations:
                    changed = re.escape(normalized[:-1] + alternations[normalized[-1]])
                    alternatives.append(changed + r"(?:e|ie)")
            part_patterns.append("(?:" + "|".join(alternatives) + ")")
        words.append("-".join(part_patterns))
    return re.compile(rf"(?<!{znak_graniczny})" + r"\s+".join(words) + rf"(?!{znak_graniczny})", re.IGNORECASE)


def wzorce_rdzeni_osoby(napis: str) -> list[re.Pattern]:
    pattern = wzorzec_osoby(napis)
    return [pattern] if pattern else []


def nazwa_bez_formy_prawnej(napis: str) -> str:
    result = napis.strip()
    for forma in sorted(FORMY_PRAWNE, key=len, reverse=True):
        pattern = ODSTEP_RAW.join(map(re.escape, forma.split()))
        result = re.sub(r"\s+" + pattern + r"\.?$", "", result, flags=re.IGNORECASE).strip()
    return result.translate(str.maketrans("", "", '„”"'))
