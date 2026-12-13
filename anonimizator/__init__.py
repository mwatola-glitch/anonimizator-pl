"""Lokalny anonimizator dokumentów finansowych."""

from collections import Counter
from dataclasses import dataclass
import re

from . import bramka, chronione, firmy, osoby, reguly
from .model import ZAKLADKA
from .odmiana import jest_terminem_umownym, wzorzec_osoby
from .zamiana import Zamiana, zamien_strony, wzorzec_fragmentu


_CZASTKI_NAZWISK = {
    "van", "von", "de", "der", "den", "da", "di", "du", "la", "le", "del", "della",
}


@dataclass(frozen=True)
class Wynik:
    strony: list[str]
    zamiany: list[Zamiana]
    raport: dict
    bramka_ok: bool


def _kawalki(tekst: str) -> list[str]:
    # Kawałek 4000 znaków z zakładką 300: parametr techniczny z pomiaru 10.12.2026
    # (dokument 1900 znaków przy num_ctx 8192 dał pełną odpowiedź modelu w 13-17 s).
    limit = 4000
    result = []
    start = 0
    while start < len(tekst):
        end = min(start + limit, len(tekst))
        if end < len(tekst):
            line_end = tekst.rfind("\n", start, end)
            if line_end > start:
                end = line_end
        if end <= start:
            end = min(start + limit, len(tekst))
        result.append(tekst[start:end])
        if end == len(tekst):
            break
        start = max(start + 1, end - ZAKLADKA)
    return result


def _typ_modelu(item: dict) -> str:
    typ = item.get("typ", "")
    if typ in {"osoba", "firma", "nip", "pesel", "regon", "krs", "kw", "rachunek", "telefon", "email", "adres", "numer"}:
        return typ
    if typ == "numer_umowy":
        return "numer"
    if typ == "kontakt":
        return "email" if "@" in item.get("tekst", "") else "telefon"
    if typ == "identyfikator":
        value = item.get("tekst", "")
        if reguly.KW.fullmatch(value):
            return "kw"
        if value.upper().startswith("PL") and len(re.sub(r"\D", "", value)) == 26:
            return "rachunek"
        if len(re.sub(r"\D", "", value)) == 10:
            return "nip"
        if len(re.sub(r"\D", "", value)) == 11:
            return "pesel"
        if len(re.sub(r"\D", "", value)) in (9, 14):
            return "regon"
        return "krs"
    return typ


def _wyglada_na_adres(value: str) -> bool:
    return bool(
        re.search(r"\d", value)
        or re.search(r"(?i)(?<!\w)(?:ul\.|al\.|pl\.|os\.|ulica\b|aleja\b)", value)
        or re.search(r"(?<!\d)\d{2}-\d{3}(?!\d)", value)
    )


def _dopuszczalny(tekst: str, kandydat: dict, lowercase_words: set[str]) -> bool:
    typ = kandydat["typ"]
    source = kandydat.get("zrodlo", "")
    # Runda 19, pomiar 13.12.2026: adres WWW zostaje z założenia (wskazanie modelu zatrzymywało 1 z 40 dokumentów),
    # a osoba, firma albo adres samymi małymi literami („sig”, „jaki”, „rolę”) to zwykły wyraz.
    if re.match(r"(?i)\s*(?:www\.|https?://)", tekst):
        return False
    if typ in {"osoba", "firma", "adres"} and source != "usun" and tekst.islower():
        return False
    if typ == "osoba":
        return osoby.dopuszczalny_kandydat(
            tekst, lowercase_words, jawny=(source == "usun")
        )
    if typ == "firma":
        return not firmy.jest_instytucja(tekst) and not firmy.jest_urzedem(tekst)
    if typ == "adres" and source in {"model", "naprawa"}:
        return not firmy.adres_bez_nazwy(tekst)
    return True


def _zgodny_z_typem(value: str, typ: str) -> bool:
    if typ in {"osoba", "firma"}:
        return any(char.isalpha() for char in value)
    if typ in ("identyfikator", "numer_umowy") or (typ == "kontakt" and "@" not in value):
        return any(char.isdigit() for char in value)
    if typ == "adres":
        return any(char.isalpha() for char in value)
    return True


def _wszystkie_kandydaty(teksty: list[str], zachowaj: list[str], klient_modelu, przejscie: str, liczniki: dict) -> list[dict]:
    out = []
    lowercase_words = osoby._male_slowa_dokumentu(teksty)
    for page_no, tekst in enumerate(teksty, 1):
        page_start = len(out)
        protected = chronione.zakresy_chronione(tekst, zachowaj)
        preserved = []
        for keep in zachowaj:
            if keep:
                preserved.extend((m.start(), m.end()) for m in re.finditer(re.escape(keep), tekst, re.IGNORECASE))
        for item in reguly.wykryj(tekst):
            if any(item.start < end and item.koniec > start for start, end in preserved):
                liczniki["odrzucone_chronione"] += 1
            elif item.typ in {"nip", "pesel", "regon", "krs", "rachunek", "telefon"} and chronione.przecina(item.start, item.koniec, protected):
                continue
            elif item.typ not in {"nip", "pesel", "regon", "krs", "rachunek", "telefon"} and any(start <= item.start and item.koniec <= end for start, end, _ in protected):
                continue
            else:
                out.append({"tekst": item.tekst, "typ": item.typ, "zrodlo": "regula", "strona": page_no})
        out.extend({**candidate, "strona": page_no} for candidate in firmy.wykryj(tekst, zachowaj))
        out.extend({**candidate, "strona": page_no} for candidate in osoby.wykryj(tekst, zachowaj))
        for chunk in _kawalki(tekst):
            for item in klient_modelu.fragmenty(chunk, zachowaj, przejscie):
                value = item.get("tekst", "")
                typ = item.get("typ", "")
                if not value or value not in chunk:
                    liczniki["zmyslone"].add((value, typ))
                    continue
                kind = _typ_modelu(item)
                if kind == "osoba" and any(
                    word[0].islower() and word.casefold() not in _CZASTKI_NAZWISK
                    for word in re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", value, re.UNICODE)
                ):
                    liczniki["niezgodne_z_typem"].add((value, typ))
                    continue
                if sum(char.isalpha() or char.isdigit() for char in value) < 2 or (
                    kind in {"numer", "nip", "pesel", "regon", "krs", "kw", "rachunek", "telefon"}
                    and sum(char.isdigit() for char in value) < 3
                ) or (
                    kind == "numer"
                    and re.fullmatch(r"(?:\d+|\d{1,3}(?:[ .]\d{3})+)[,.]\d{1,2}", value) is not None
                ) or (
                    kind == "telefon" and sum(char.isdigit() for char in value) < 9
                ):
                    liczniki["niezgodne_z_typem"].add((value, typ))
                    continue
                if kind == "numer" and (
                    re.fullmatch(r"\d{1,2}:\d{2}(?::\d{2})?", value)
                    or (
                        re.search(r"(?<!\d)(?:19|20)\d{2}(?!\d)", value)
                        and len(re.findall(r"\d+", value)) == 1
                        and len(re.findall(r"[^\W\d_]+", value, re.UNICODE)) >= 2
                    )
                    or sum(
                        word.islower()
                        for word in re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", value, re.UNICODE)
                    ) >= 2
                ):
                    liczniki["niezgodne_z_typem"].add((value, typ))
                    continue
                if not _zgodny_z_typem(value, typ):
                    liczniki["niezgodne_z_typem"].add((value, typ))
                    continue
                if re.match(
                    r"(?i)^(?:Sąd(?:u|em|zie|owi)?\b|Krajow\w*\s+Rejestr\w*\b|[§$]\s*\d)",
                    value,
                ):
                    liczniki["niezgodne_z_typem"].add((value, typ))
                    continue
                if re.match(r"(?i)^Urz(?:ąd|ędu|ędem|ędzie|ędowi)\b", value):
                    liczniki["niezgodne_z_typem"].add((value, typ))
                    continue
                if kind == "adres" and not _wyglada_na_adres(value):
                    liczniki["niezgodne_z_typem"].add((value, typ))
                    continue
                if kind in {"osoba", "firma"} and jest_terminem_umownym(value):
                    liczniki["terminy"].add((value, kind))
                    continue
                # Ochrona i allowlista działają także dla wyniku lokalnego modelu.
                pattern = firmy.wzorzec_zamiany(value, flags=0) if kind == "firma" else wzorzec_fragmentu(value)
                occurrences = list(pattern.finditer(tekst))
                if not occurrences:
                    continue
                overlaps = any(chronione.przecina(m.start(), m.end(), protected) for m in occurrences)
                if any(value.casefold() == keep.casefold() for keep in zachowaj) or overlaps:
                    liczniki["odrzucone_chronione"] += 1
                    continue
                if kind not in ("osoba", "firma", "adres", "nip", "pesel", "regon", "krs", "kw", "rachunek", "telefon", "email", "numer"):
                    continue
                out.append({"tekst": value, "typ": kind, "zrodlo": "model" if przejscie == "wykrycie" else "naprawa", "strona": page_no})
        page_candidates = out[page_start:]
        aliases = [
            firmy.alias_zwinięty(candidate["tekst"])
            for candidate in page_candidates
            if candidate["typ"] in {"firma", "osoba"}
        ]
        dispersed = [
            {"tekst": match.group(), "typ": "firma", "zrodlo": "firmy", "strona": page_no}
            for match in firmy.rozstrzelone_podejrzane(tekst, aliases)
        ]
        out[page_start:page_start] = dispersed
    return [candidate for candidate in out if _dopuszczalny(candidate["tekst"], candidate, lowercase_words)]


def _deduplikuj(kandydaci: list[dict]) -> list[dict]:
    result, known = [], set()
    for candidate in kandydaci:
        key = (candidate["tekst"], candidate["typ"])
        if key not in known:
            result.append(candidate)
            known.add(key)
    return result


def _zastosuj(wejscie: list[str], kandydaci: list[dict]):
    return zamien_strony(wejscie, _deduplikuj(kandydaci))


def _osoby(kandydaci: list[dict]) -> list[str]:
    return list(dict.fromkeys(c["tekst"] for c in kandydaci if c["typ"] == "osoba"))


def _gate_model(teksty: list[str], zachowaj: list[str], klient_modelu, liczniki: dict) -> list[dict]:
    return _wszystkie_kandydaty(teksty, zachowaj, klient_modelu, "bramka", liczniki)


def anonimizuj(
    strony: list[str], zachowaj: list[str], klient_modelu, naprawy: int = 2,
    strony_raw: list[str] | None = None, usun: list[str] | None = None,
) -> Wynik:
    import time
    started = time.monotonic()
    counters = {"odrzucone_chronione": 0, "zmyslone": set(), "niezgodne_z_typem": set(), "terminy": set()}
    replacements: list[Zamiana] = []
    output: list[str] = []
    reasons: list[str] = []
    used_repairs = 0
    gate_ok = False
    try:
        firmy_raw = [
            {**candidate, "strona": page_no, "raw": True}
            for page_no, page in enumerate(strony_raw or [], 1)
            for candidate in firmy.wykryj(page, zachowaj, raw=True)
            # Ten sam filtr co przy zamianie: instytucja i urząd zostają w tekście, więc bramka ich nie szuka (runda 18).
            if not firmy.jest_instytucja(candidate["tekst"]) and not firmy.jest_urzedem(candidate["tekst"])
        ]
        explicit = []
        for value in usun or []:
            words = re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", value, re.UNICODE)
            if not words:
                continue
            kind = "osoba" if osoby._is_name_form(words[0]) else "firma"
            pattern = wzorzec_osoby(value) if kind == "osoba" else firmy.wzorzec_zamiany(value)
            explicit.extend(
                {"tekst": value, "typ": kind, "zrodlo": "usun", "strona": page_no}
                for page_no, page in enumerate(strony, 1)
                if pattern and pattern.search(page)
            )
        candidates = explicit + firmy_raw + _wszystkie_kandydaty(strony, zachowaj, klient_modelu, "wykrycie", counters)
        lowercase_words = osoby._male_slowa_dokumentu(strony)
        candidates = [candidate for candidate in candidates if _dopuszczalny(candidate["tekst"], candidate, lowercase_words)]
        original_protected = [bramka.wartosci_chronione(page, zachowaj) for page in strony]
        candidates = _deduplikuj(candidates)
        for attempt in range(max(0, naprawy) + 1):
            output, replacements = _zastosuj(strony, candidates)
            reasons = bramka.powody_regul(output, zachowaj)
            reasons += bramka.powody_rdzeni(output, _osoby(candidates))
            reasons += bramka.powody_usun(output, usun or [])
            reasons += bramka.powody_firm_raw(output, firmy_raw)
            reasons += bramka.powody_rozstrzelonych(output, candidates)
            new_protected = [bramka.wartosci_chronione(page, zachowaj) for page in output]
            if new_protected != original_protected:
                reasons.append("chronione, zakres został zmieniony")
            findings = _gate_model(output, zachowaj, klient_modelu, counters)
            findings = [
                c for c in _deduplikuj(findings)
                if not bramka.jest_zamiennikiem(c["tekst"])
                and bramka.powody_znalezisk([c])
            ]
            if not findings and not reasons:
                gate_ok = True
                break
            if findings and attempt >= max(0, naprawy):
                reasons.extend(bramka.powody_znalezisk(findings))
            if attempt >= max(0, naprawy) or not findings:
                break
            used_repairs += 1
            naprawione_kawalki = []
            for finding in findings:
                text = finding.get("tekst", "")
                if not bramka._TOKEN_ZAMIANY.search(text):
                    continue
                parts = bramka._TOKEN_ZAMIANY.split(text)
                for part in parts:
                    value = part.strip(" \t\r\n.,;:-()\"'")
                    typ = finding.get("typ", "")
                    if (
                        sum(char.isalpha() for char in value) < 3
                        or sum(char.isalpha() or char.isdigit() for char in value) < 2
                        or (typ in {"numer", "nip", "pesel", "regon", "krs", "kw", "rachunek", "telefon"}
                            and sum(char.isdigit() for char in value) < 3)
                        or value not in strony[finding.get("strona", 1) - 1]
                        or (typ in {"osoba", "firma"} and jest_terminem_umownym(value))
                        # Kawałek z naprawy przechodzi tę samą kontrolę co fragment modelu: wyraz samymi małymi literami
                        # i adres bez cyfry ani ulicy odpadają (pomiar 13.12.2026: „pdf” z nazwy pliku 28 razy jako adres).
                        or (typ in {"osoba", "firma", "adres"} and value.islower())
                        or (typ == "adres" and not _wyglada_na_adres(value))
                    ):
                        continue
                    kawalek = {
                        "tekst": value,
                        "typ": typ,
                        "zrodlo": "naprawa",
                        "strona": finding.get("strona", 1),
                    }
                    if _dopuszczalny(value, kawalek, lowercase_words):
                        naprawione_kawalki.append(kawalek)
            candidates.extend(naprawione_kawalki)
            candidates.extend(findings)
            candidates = _deduplikuj(candidates)
        if not gate_ok:
            output = []
    finally:
        klient_modelu.zwolnij()
    counts = Counter(item.typ for item in replacements)
    report = {
        "model": getattr(klient_modelu, "model", "atrapa"),
        "czas_s": round(time.monotonic() - started, 3),
        "liczba_stron": len(strony),
        "zamiany_wg_typu": dict(counts),
        "liczba_osob": len({x.zamiennik for x in replacements if x.typ == "osoba"}),
        "liczba_firm": len({x.zamiennik for x in replacements if x.typ == "firma"}),
        "odrzucone_zmyslone": len(counters["zmyslone"]),
        "odrzucone_chronione": counters["odrzucone_chronione"],
        "odrzucone_niezgodne_z_typem": len(counters["niezgodne_z_typem"]),
        "odrzucone_terminy": len(counters["terminy"]),
        "podzialy": getattr(klient_modelu, "podzialy", 0),
        "naprawy": used_repairs,
        "usuniete_z_listy": sum(1 for item in replacements if item.zrodlo == "usun"),
        "bramka": {"wynik": "ok" if gate_ok else "blad", "powody": list(dict.fromkeys(reasons))},
    }
    return Wynik(output, replacements, report, gate_ok)


__all__ = ["Zamiana", "Wynik", "anonimizuj"]
