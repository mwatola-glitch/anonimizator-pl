"""Deterministyczne podmienianie zakresów; model nie przepisuje tekstu."""

import re
from dataclasses import dataclass

from . import firmy
from . import chronione
from .odmiana import nazwa_bez_formy_prawnej, rdzenie_osoby, wzorzec_osoby


@dataclass(frozen=True)
class Zamiana:
    oryginal: str
    zamiennik: str
    typ: str
    strona: int
    zrodlo: str


TYPY = {"nip": "NIP", "pesel": "PESEL", "regon": "REGON", "krs": "KRS", "rachunek": "RACHUNEK", "telefon": "TELEFON", "email": "EMAIL", "adres": "ADRES", "numer": "NUMER"}


class Rejestr:
    def __init__(self):
        self.osoby: list[tuple[list[str], str]] = []
        self.firmy: list[tuple[str, str | None, str]] = []

    def token(self, napis: str, typ: str) -> str:
        if typ == "osoba":
            roots = rdzenie_osoby(napis)
            for existing_roots, token in self.osoby:
                # Pełne wektory rdzeni łączą odmiany; wspólne nazwisko nie łączy
                # dwóch różnych osób, które mogą mieć to samo nazwisko.
                if len(roots) > 1 and roots == existing_roots:
                    return token
                if len(roots) == 1 and roots[0] in existing_roots:
                    matches = [item for item, _ in self.osoby if roots[0] in item]
                    if len(matches) == 1:
                        return token
            token = f"[OSOBA {len(self.osoby) + 1}]"
            self.osoby.append((roots, token))
            return token
        if typ == "firma":
            short = nazwa_bez_formy_prawnej(napis)
            core = firmy.rdzen_pierwszego_wyrazu(napis)
            core_key = core[0] if core else None
            for name, existing_core, token in self.firmy:
                if name == short or name == napis or short == name or (core_key and core_key == existing_core):
                    return token
            token = f"[FIRMA {len(self.firmy) + 1}]"
            self.firmy.append((short, core_key, token))
            return token
        return f"[{TYPY.get(typ, 'NUMER')}]"


def zamien_strony(strony: list[str], kandydaci: list[dict], zrodlo: str = "model") -> tuple[list[str], list[Zamiana]]:
    rejestr = Rejestr()
    # Encje są przydzielane w kolejności ich pierwszego wystąpienia w dokumencie.
    encje = []
    for candidate in kandydaci:
        tekst, typ = candidate["tekst"], candidate["typ"]
        if tekst and typ in ("osoba", "firma"):
            offsets = []
            base = 0
            if typ == "osoba":
                pattern = wzorzec_osoby(tekst)
                words = re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", tekst, re.UNICODE)
                patterns = [pattern] if pattern else []
                patterns.extend(single for word in words if (single := wzorzec_osoby(word)))
            else:
                short = nazwa_bez_formy_prawnej(tekst)
                patterns = [re.compile(re.escape(value), re.IGNORECASE) for value in dict.fromkeys((tekst, short)) if value]
                core = firmy.rdzen_pierwszego_wyrazu(tekst)
                if core and not candidate.get("bez_rdzenia"):
                    patterns.append(core[1])
            for page in strony:
                offsets.extend(base + match.start() for pattern in patterns for match in pattern.finditer(page))
                base += len(page) + len("\f")
            first = min(offsets, default=float("inf"))
            encje.append((first, -len(rdzenie_osoby(tekst)), tekst, typ))
    for _, _, tekst, typ in sorted(encje):
        rejestr.token(tekst, typ)

    variants = []
    for candidate in kandydaci:
        tekst, typ = candidate["tekst"], candidate["typ"]
        token = rejestr.token(tekst, typ)
        if typ == "osoba":
            pattern = wzorzec_osoby(tekst)
            if pattern:
                variants.append((pattern, token, typ, tekst, tekst, candidate.get("zrodlo", zrodlo)))
            words = re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", tekst, re.UNICODE)
            for word in words:
                word_pattern = wzorzec_osoby(word)
                if word_pattern:
                    variants.append((word_pattern, token, typ, word, tekst, candidate.get("zrodlo", zrodlo)))
        elif typ == "firma":
            alias = nazwa_bez_formy_prawnej(tekst)
            for value in dict.fromkeys((tekst, alias)):
                if value:
                    variants.append((re.compile(re.escape(value), re.IGNORECASE), token, typ, value, tekst, candidate.get("zrodlo", zrodlo)))
            core = firmy.rdzen_pierwszego_wyrazu(tekst)
            if core and not candidate.get("bez_rdzenia"):
                variants.append((core[1], token, typ, core[0], tekst, candidate.get("zrodlo", zrodlo)))
        else:
            variants.append((re.compile(re.escape(tekst)), token, typ, tekst, tekst, candidate.get("zrodlo", zrodlo)))

    output = []
    changes = []
    for page_index, page in enumerate(strony, 1):
        found = []
        protected = chronione.zakresy_chronione(page)
        for pattern, token, typ, original, candidate_literal, source in variants:
            for match in pattern.finditer(page):
                if typ == "telefon" and chronione.przecina(match.start(), match.end(), protected):
                    continue
                match_source = source
                if match.group() != original or (typ == "firma" and match.group() != candidate_literal):
                    match_source = "odmiana"
                found.append((match.start(), match.end(), token, typ, match.group(), match_source))
        # Nakładające się zakresy: dłuższy ma pierwszeństwo.
        selected = []
        for item in sorted(found, key=lambda x: (-(x[1] - x[0]), x[0])):
            if any(item[0] < other[1] and item[1] > other[0] for other in selected):
                continue
            selected.append(item)
        for start, end, token, typ, original, source in sorted(selected, key=lambda x: x[0], reverse=True):
            page = page[:start] + token + page[end:]
            changes.append(Zamiana(original, token, typ, page_index, source))
        output.append(page)
    return output, changes
