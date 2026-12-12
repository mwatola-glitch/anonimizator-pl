"""Zakresy tekstu, których anonimizator ma bezwarunkowo zachować."""

import re

# Waluty i wzorce zakresów chronionych ustalone w projekcie 10.12.2026; testy utrwalają ich granice.
WALUTA = r"(?:zł|PLN|EUR|USD|gr|złotych|złote|złoty|złotego|złotymi|euro)"
KWOTA = rf"(?<![\d,.])(?:\d{{1,3}}(?:[ \u00a0.]\d{{3}})+|\d+)(?:,\d{{1,2}})?[ \u00a0]?(?:(?:mln|mld|tys\.)[ \u00a0]+)?{WALUTA}(?!\w)"


def zakresy_chronione(tekst: str, zachowaj: list[str] | None = None) -> list[tuple[int, int, str]]:
    znalezione: list[tuple[int, int, str]] = []
    wzorce = [
        KWOTA,
        r"(?<!\w)\d+(?:[,.]\d+)?\s*%(?!\w)",
        r"(?<!\w)(?:\d+(?:[,.]\d+)?\s+)?p\.\s*p\.(?!\w)",
        r"(?<!\w)(?:WIBOR|EURIBOR)\s+\d+\s*[MY](?:\s*\+\s*\d+(?:[,.]\d+)?\s*p\.\s*p\.)?",
        r"(?<!\w)\d+\s*(?:dni|dnia|dzień|dniami|miesięcy|miesiące|miesiąc|lat|lata|rok|roku)(?!\w)",
        r"(?<!\d)\d{1,2}\.\d{1,2}\.\d{4}(?:\s*r\.)?(?!\d)",
        r"(?<!\d)\d{4}-\d{2}-\d{2}(?:[ \t]+\d{2}:\d{2})?(?!\d)",
        r"(?<!\d)\d{2}-\d{2}-\d{4}(?!\d)",
        r"(?<!\w)\d{1,2}\s+(?:stycznia|lutego|marca|kwietnia|maja|czerwca|lipca|sierpnia|września|października|listopada|grudnia)\s+\d{4}(?:\s*r\.)?(?!\w)",
        r"(?<!\d)\d{4}\s+(?:r\.|roku)(?!\w)",
    ]
    for wzorzec in wzorce:
        for match in re.finditer(wzorzec, tekst, re.IGNORECASE):
            znalezione.append((match.start(), match.end(), match.group()))
    for match in re.finditer(r"(?<![\d/])(\d{4})/(\d{2})(?![\d/])", tekst):
        if int(match.group(2)) == (int(match.group(1)) + 1) % 100:
            znalezione.append((match.start(), match.end(), match.group()))
    for nazwa in zachowaj or []:
        if not nazwa:
            continue
        for match in re.finditer(re.escape(nazwa), tekst, re.IGNORECASE):
            znalezione.append((match.start(), match.end(), match.group()))
    # Złączenie duplikatów tego samego zakresu chroni przed podwójnym liczeniem,
    # a zachowuje osobne wystąpienia tekstu, bo raport liczy każde wystąpienie.
    return sorted(set(znalezione), key=lambda x: (x[0], x[1]))


def przecina(start: int, koniec: int, zakresy: list[tuple[int, int, str]]) -> bool:
    return any(start < b and koniec > a for a, b, _ in zakresy)
