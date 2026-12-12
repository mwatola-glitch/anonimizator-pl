#!/usr/bin/env python3
"""Ocena modeli na fiksturach za pomocą lokalnej Ollamy."""

import argparse
import json
from pathlib import Path
import re
import sys
import time

from anonimizator import anonimizuj
from anonimizator.model import BladModelu, OllamaKlient
from anonimizator.odmiana import nazwa_bez_formy_prawnej


def _metryki(text: str, data: dict) -> tuple[int, int]:
    leaks = _wycieki(text, data)
    damages = sum(value not in text for value in data["zostaje"])
    return len(leaks), damages


def _wycieki(text: str, data: dict) -> list[str]:
    leaks = []
    excluded_person_words = {
        "pan", "pana", "panu", "panem", "panie", "pani", "panią", "państwo", "państwa", "p."
    }
    for item in data["znika"]:
        value, kind = item["napis"], item["typ"]
        if kind == "osoba":
            words = [
                word for word in value.split()
                if not re.fullmatch(r"[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]\.", word)
                and word.casefold() not in excluded_person_words
                and any(char.isalpha() for char in word)
            ]
            leaked = any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text) for word in words)
        elif kind == "firma":
            short = nazwa_bez_formy_prawnej(value)
            leaked = value in text or short in text
        else:
            leaked = value in text
        if leaked:
            leaks.append(value)
    return leaks


class _PustyKlient:
    model = "bez-modelu"

    def fragmenty(self, tekst, zachowaj, przejscie):
        return []

    def zwolnij(self):
        return None


def _niewykryte(zamiany, data: dict) -> list[str]:
    covered = [item.oryginal for item in zamiany]
    return [item["napis"] for item in data["znika"] if not any(item["napis"] in value for value in covered)]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Ocena lokalnego modelu na fiksturach anonimizatora")
    parser.add_argument("katalog")
    parser.add_argument("--model", nargs="+")
    parser.add_argument("--ollama", default="http://127.0.0.1:11434")
    parser.add_argument("--bez-modelu", action="store_true")
    args = parser.parse_args(argv)
    models = ["bez-modelu"] if args.bez_modelu else (args.model or ["qwen3.5:9b"])
    records = sorted(Path(args.katalog).glob("*.json"))
    if not records:
        print("Katalog nie zawiera fikstur JSON", file=sys.stderr)
        return 2
    print("model | dokument | bramka OK/STOP | wycieki | szkody | naprawy | czas")
    for model_name in models:
        leaks = damages = ok = elapsed = 0
        for metadata_file in records:
            source = metadata_file.with_suffix(".txt")
            if not source.exists():
                continue
            data = json.loads(metadata_file.read_text(encoding="utf-8"))
            pages = source.read_text(encoding="utf-8").split("\f")
            started = time.monotonic()
            try:
                client = _PustyKlient() if args.bez_modelu else OllamaKlient(args.ollama, model_name)
                result = anonimizuj(pages, data["zachowaj"], client)
            except BladModelu as exc:
                print(f"Błąd Ollamy: {exc}", file=sys.stderr)
                return 4
            elapsed += time.monotonic() - started
            text = "\f".join(result.strony)
            if result.bramka_ok:
                leak_names = _wycieki(text, data)
                leak_count = len(leak_names)
                _, damage_count = _metryki(text, data)
            else:
                leak_names = _niewykryte(result.zamiany, data)
                leak_count = len(leak_names)
                _, damage_count = _metryki(text, data)
            leaks += leak_count
            damages += damage_count
            ok += int(result.bramka_ok)
            rendered_leaks = ", ".join(leak_names) if leak_names else "-"
            status = "OK" if result.bramka_ok else "STOP"
            print(f"{model_name} | {metadata_file.stem} | {status} | {leak_count}: {rendered_leaks} | {damage_count} | {result.raport['naprawy']} | {time.monotonic() - started:.1f}s")
        print(f"{model_name} | PODSUMOWANIE | {ok}/{len(records)} OK | wycieki {leaks} | szkody {damages} | czas {elapsed:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
