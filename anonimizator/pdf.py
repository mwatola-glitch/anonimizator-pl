"""Wczytywanie tekstu lub stron PDF bez OCR."""

import subprocess
from pathlib import Path


class BrakWarstwyTekstowej(Exception):
    pass


def wczytaj(path: str | Path) -> list[str]:
    source = Path(path)
    if source.suffix.lower() == ".txt":
        return source.read_text(encoding="utf-8").split("\f")
    return _wczytaj_pdf(source, "-layout")


def wczytaj_raw(path: str | Path) -> list[str]:
    return _wczytaj_pdf(Path(path), "-raw")


def _wczytaj_pdf(source: Path, tryb: str) -> list[str]:
    if source.suffix.lower() != ".pdf":
        raise ValueError("Obsługiwane są pliki .txt i .pdf")
    info = subprocess.run(["pdfinfo", str(source)], check=True, capture_output=True, text=True)
    count = next((int(line.split(":", 1)[1].strip()) for line in info.stdout.splitlines() if line.startswith("Pages:")), None)
    if count is None:
        raise ValueError("Nie udało się odczytać liczby stron PDF")
    pages = []
    for page in range(1, count + 1):
        result = subprocess.run(["pdftotext", tryb, "-f", str(page), "-l", str(page), str(source), "-"], check=True, capture_output=True)
        pages.append(result.stdout.decode("utf-8", errors="replace").rstrip("\f\n"))
    if all(not page.strip() for page in pages):
        raise BrakWarstwyTekstowej("PDF nie zawiera warstwy tekstowej")
    return pages
