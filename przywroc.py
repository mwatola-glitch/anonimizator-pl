#!/usr/bin/env python3
"""CLI przywracania oryginałów z tekstu i śladu anonimizacji."""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from anonimizator.model import BladModelu, OllamaKlient, sprawdz_url
from anonimizator.przywracanie import przywroc


def _argumenty():
    parser = argparse.ArgumentParser(description="Przywróć oryginały w tekście na podstawie śladu anonimizacji")
    parser.add_argument("plik", help="plik odpowiedzi tekstowej UTF-8")
    parser.add_argument("--slad", required=True, help="plik JSON utworzony przez anonimizuj.py --slad")
    parser.add_argument("--wyjscie", required=True, help="plik wynikowy")
    parser.add_argument("--odmiana", action="store_true", help="dopasuj formy osób do zdań lokalnym modelem")
    # Domyślny model odmiany: pomiar 16.12.2026 na 13 fikstur (53 wystąpienia osób, docs/pomiar-2026-12-10.md):
    # Bielik 11B i qwen3:14b po 36/53 form zgodnych z oryginałem, qwen3.5:9b 27/53, bez odmiany 32/53.
    parser.add_argument("--model", default=os.environ.get("ANONIMIZATOR_MODEL_ODMIANY", "SpeakLeash/bielik-11b-v3.0-instruct:Q4_K_M"))
    parser.add_argument("--ollama", default=os.environ.get("ANONIMIZATOR_OLLAMA", "http://127.0.0.1:11434"))
    return parser.parse_args()


def _wczytaj_slad(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8", newline="") as plik:
        slad = json.load(plik)
    if not isinstance(slad, list) or any(
        not isinstance(wpis, dict)
        or not isinstance(wpis.get("oryginal"), str)
        or not isinstance(wpis.get("zamiennik"), str)
        for wpis in slad
    ):
        raise ValueError("Ślad musi być listą obiektów z napisami oryginal i zamiennik")
    return slad


def _zapisz_atomowo(path: Path, tekst: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as plik:
            plik.write(tekst)
            plik.flush()
            os.fsync(plik.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _atrapa_odmiany(path: str):
    entries = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(entries, list) or any(
        not isinstance(entry, dict)
        or not isinstance(entry.get("nazwa"), str)
        or not isinstance(entry.get("forma"), str)
        for entry in entries
    ):
        raise ValueError("Atrapa odmiany musi być listą obiektów z napisami nazwa i forma")
    formy = {entry["nazwa"]: entry["forma"] for entry in entries}

    class Atrapa:
        def forma(self, zdanie: str, nazwa: str) -> str:
            del zdanie
            return formy.get(nazwa, nazwa)

    return Atrapa()


def main() -> int:
    args = _argumenty()
    try:
        with Path(args.plik).open("r", encoding="utf-8", newline="") as plik:
            tekst = plik.read()
        slad = _wczytaj_slad(Path(args.slad))
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"Nie można wczytać danych: {exc}", file=sys.stderr)
        return 2

    odmiana = None
    if args.odmiana:
        try:
            atrapa_path = os.environ.get("ANONIMIZATOR_ATRAPA_ODMIANY")
            if atrapa_path:
                odmiana = _atrapa_odmiany(atrapa_path)
            else:
                sprawdz_url(args.ollama)
                odmiana = OllamaKlient(args.ollama, args.model)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Nie można przygotować klienta: {exc}", file=sys.stderr)
            return 2
    try:
        wynik = przywroc(tekst, slad, odmiana=odmiana)
    except BladModelu as exc:
        print(str(exc), file=sys.stderr)
        return 4
    try:
        _zapisz_atomowo(Path(args.wyjscie), wynik.tekst)
    except OSError as exc:
        print(f"Nie można zapisać wyniku: {exc}", file=sys.stderr)
        return 2

    raport = {
        "wystapienia": wynik.wystapienia,
        "tokeny": wynik.tokeny,
        "niejednoznaczne": wynik.niejednoznaczne,
        "nieznane": wynik.nieznane,
    }
    if wynik.odmiana is not None:
        raport["odmiana"] = wynik.odmiana
    print(json.dumps(raport, ensure_ascii=False))
    return 3 if wynik.niejednoznaczne or wynik.nieznane else 0


if __name__ == "__main__":
    raise SystemExit(main())
