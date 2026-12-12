#!/usr/bin/env python3
"""CLI lokalnego anonimizatora."""

import argparse
import json
import os
from pathlib import Path
import sys
import subprocess
import tempfile

from anonimizator import anonimizuj
from anonimizator.konwersja import _ARKUSZE, _TEKSTOWE, arkusze_csv, do_pdf
from anonimizator.model import BladModelu, OllamaKlient, sprawdz_url
from anonimizator.pdf import BrakWarstwyTekstowej, wczytaj, wczytaj_raw


def _slad(path: str, changes) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = [{"oryginal": x.oryginal, "zamiennik": x.zamiennik, "typ": x.typ, "strona": x.strona} for x in changes]
    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _atrapa(path: str):
    from tests.atrapa import AtrapaModelu
    entries = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError("Plik atrapy musi zawierać listę JSON")
    return AtrapaModelu(lambda text, _keep, _pass: [x for x in entries if isinstance(x, dict) and isinstance(x.get("tekst"), str) and x["tekst"] in text])


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Lokalna anonimizacja stron tekstowych PDF lub TXT")
    result.add_argument("plik")
    result.add_argument("--wyjscie", required=True)
    result.add_argument("--zachowaj", action="append", default=[])
    result.add_argument("--usun", action="append", default=[])
    result.add_argument("--model", default=os.environ.get("ANONIMIZATOR_MODEL", "qwen3.5:9b"))
    result.add_argument("--ollama", default=os.environ.get("ANONIMIZATOR_OLLAMA", "http://127.0.0.1:11434"))
    result.add_argument("--naprawy", type=int, default=2)
    result.add_argument("--slad")
    return result


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        sprawdz_url(args.ollama)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    try:
        source = Path(args.plik)
        suffix = source.suffix.lower()
        if suffix in _TEKSTOWE:
            with tempfile.TemporaryDirectory() as directory:
                converted = do_pdf(source, directory)
                pages = wczytaj(converted)
                pages_raw = wczytaj_raw(converted)
        elif suffix in _ARKUSZE:
            with tempfile.TemporaryDirectory() as directory:
                pages = arkusze_csv(source, directory)
            pages_raw = None
        else:
            pages = wczytaj(source)
            pages_raw = wczytaj_raw(source) if suffix == ".pdf" else None
    except BrakWarstwyTekstowej as exc:
        print(str(exc), file=sys.stderr)
        return 5
    except (OSError, ValueError, UnicodeError, subprocess.CalledProcessError) as exc:
        print(f"Nie można wczytać dokumentu: {exc}", file=sys.stderr)
        return 2
    try:
        model = _atrapa(os.environ["ANONIMIZATOR_ATRAPA"]) if os.environ.get("ANONIMIZATOR_ATRAPA") else OllamaKlient(args.ollama, args.model)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Nie można przygotować klienta: {exc}", file=sys.stderr)
        return 2
    try:
        result = anonimizuj(pages, args.zachowaj, model, naprawy=args.naprawy, strony_raw=pages_raw, usun=args.usun)
    except BladModelu as exc:
        print(str(exc), file=sys.stderr)
        return 4
    out = Path(args.wyjscie)
    out.mkdir(parents=True, exist_ok=True)
    if result.bramka_ok:
        (out / "strony.txt").write_text("\f".join(result.strony), encoding="utf-8")
    (out / "raport.json").write_text(json.dumps(result.raport, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.slad:
        _slad(args.slad, result.zamiany)
    return 0 if result.bramka_ok else 3


if __name__ == "__main__":
    raise SystemExit(main())
