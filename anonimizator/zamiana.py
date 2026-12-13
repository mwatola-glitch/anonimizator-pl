"""Deterministyczne podmienianie zakresów; model nie przepisuje tekstu."""

import re
from dataclasses import dataclass

from . import chronione, firmy
from .odmiana import jest_terminem_umownym, rdzenie_osoby, wzorzec_osoby


@dataclass(frozen=True)
class Zamiana:
    oryginal: str
    zamiennik: str
    typ: str
    strona: int
    zrodlo: str


TYPY = {"nip": "NIP", "pesel": "PESEL", "regon": "REGON", "krs": "KRS", "kw": "KW", "rachunek": "RACHUNEK", "telefon": "TELEFON", "email": "EMAIL", "adres": "ADRES", "numer": "NUMER"}
TYPY_CYFROWE = {"nip", "pesel", "regon", "krs", "rachunek", "telefon"}


def wzorzec_fragmentu(tekst: str) -> re.Pattern:
    granica_przed = r"(?<![^\W_])" if tekst and re.match(r"[^\W_]", tekst[0], re.UNICODE) else ""
    granica_po = r"(?![^\W_])" if tekst and re.match(r"[^\W_]", tekst[-1], re.UNICODE) else ""
    return re.compile(granica_przed + re.escape(tekst) + granica_po)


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
            short = " ".join(firmy.alias(napis).split())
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
    from . import osoby

    lowercase_words = osoby._male_slowa_dokumentu(strony)

    def firm_patterns(candidate):
        variants = firmy.wzorce_zamian(candidate)
        name = firmy.alias(candidate["tekst"])
        if len(name.split()) == 1 and name.casefold() in lowercase_words:
            variants = [(value, pattern) for value, pattern in variants if value != name]
        return variants

    def matches(pattern, page, typ, source=""):
        for match in pattern.finditer(page):
            # Runda 19, pomiar 13.12.2026: wystąpienie samymi małymi literami nie jest osobą ani firmą bez względu na drogę
            # (odmiana nazwiska z odpisu wersalikami trafiała w „na jaki”, alias firmy w „sig”); lista --usun zostaje pełna.
            domain_after_www_label = bool(re.search(r"(?i)www\s*:\s*$", page[max(0, match.start() - 12):match.start()]))
            w_adresie = domain_after_www_label or page[match.start() - 1:match.start()] in ("@", ".", "/")
            if typ in ("osoba", "firma") and source != "usun" and not w_adresie and match.group().islower():
                continue
            if typ == "firma" and not domain_after_www_label and match.group().islower() and any(
                word.casefold() in lowercase_words
                for word in re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", match.group(), re.UNICODE)
            ):
                continue
            yield match

    # Encje są przydzielane w kolejności ich pierwszego wystąpienia w dokumencie.
    encje = []
    for candidate in kandydaci:
        tekst, typ = candidate["tekst"], candidate["typ"]
        if tekst and typ in ("osoba", "firma"):
            offsets = []
            base = 0
            if typ == "osoba":
                if " - " in tekst or re.search(r"(?<!\w)[A-ZĄĆĘŁŃÓŚŹŻ]\. ", tekst):
                    patterns = [wzorzec_fragmentu(tekst)]
                else:
                    pattern = wzorzec_osoby(tekst)
                    words = re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", tekst, re.UNICODE)
                    patterns = [pattern] if pattern else []
                    patterns.extend(
                        single for word in words
                        if word[0].isupper() and (single := wzorzec_osoby(word))
                    )
            else:
                patterns = [pattern for _, pattern in firm_patterns(candidate)]
            for page in strony:
                offsets.extend(base + match.start() for pattern in patterns for match in matches(pattern, page, typ, candidate.get("zrodlo", "")))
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
            if " - " in tekst or re.search(r"(?<!\w)[A-ZĄĆĘŁŃÓŚŹŻ]\. ", tekst):
                variants.append((wzorzec_fragmentu(tekst), token, typ, tekst, tekst, candidate.get("zrodlo", zrodlo)))
            else:
                pattern = wzorzec_osoby(tekst)
                if pattern:
                    variants.append((pattern, token, typ, tekst, tekst, candidate.get("zrodlo", zrodlo)))
                words = re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", tekst, re.UNICODE)
                for word in words:
                    word_pattern = (
                        wzorzec_osoby(word)
                        if word[0].isupper() and not jest_terminem_umownym(word)
                        else None
                    )
                    if word_pattern:
                        variants.append((word_pattern, token, typ, word, tekst, candidate.get("zrodlo", zrodlo)))
        elif typ == "firma":
            for value, pattern in firm_patterns(candidate):
                variants.append((pattern, token, typ, value, tekst, candidate.get("zrodlo", zrodlo)))
        else:
            variants.append((wzorzec_fragmentu(tekst), token, typ, tekst, tekst, candidate.get("zrodlo", zrodlo)))

    output = []
    changes = []
    for page_index, page in enumerate(strony, 1):
        found = []
        protected = chronione.zakresy_chronione(page)
        for pattern, token, typ, original, candidate_literal, source in variants:
            for match in matches(pattern, page, typ, source):
                if typ in TYPY_CYFROWE and chronione.przecina(match.start(), match.end(), protected):
                    continue
                if typ not in TYPY_CYFROWE and any(start <= match.start() and match.end() <= end for start, end, _ in protected):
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
