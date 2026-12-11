"""Konwersja plików Office do formatów czytanych przez anonimizator."""

import os
import shutil
import subprocess
from pathlib import Path


_TEKSTOWE = {".docx", ".doc", ".odt", ".rtf"}
_ARKUSZE = {".xlsx", ".xls", ".ods"}
_CSV_FILTER = "Text - txt - csv (StarCalc):59,34,76,1,,0,false,true,true,false,false,-1"


def _konwertuj(sciezka: str | Path, katalog: str | Path, format_docelowy: str) -> Path:
    source = Path(sciezka)
    output = Path(katalog)
    if source.suffix.lower() not in (_TEKSTOWE if format_docelowy == "pdf" else _ARKUSZE):
        raise ValueError(f"Nieobsługiwane rozszerzenie pliku Office: {source.suffix}")
    output.mkdir(parents=True, exist_ok=True)
    executable = shutil.which("soffice")
    if executable is None:
        raise ValueError("Brak LibreOffice (soffice) wymaganego do konwersji plików Office")

    profile = output / ".profil-libreoffice"
    profile.mkdir(exist_ok=True)
    command = [
        executable,
        "--headless",
        f"-env:UserInstallation={profile.resolve().as_uri()}",
        "--convert-to",
        f"{format_docelowy}:{_CSV_FILTER}" if format_docelowy == "csv" else format_docelowy,
        "--outdir",
        str(output),
        str(source),
    ]
    try:
        # LibreOffice formatuje kwoty według LANG (pomiar 11.12.2026: en_US daje „300,000.00 zł”, pl_PL
        # „300\u00a0000,00 zł”; własne dane regionalne LibreOffice działają bez locale systemu).
        srodowisko = {**os.environ, "LANG": "pl_PL.UTF-8", "LC_ALL": "pl_PL.UTF-8"}
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=60, env=srodowisko)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Przekroczono limit 60 s konwersji LibreOffice") from exc
    except FileNotFoundError as exc:
        raise ValueError("Nie można uruchomić LibreOffice (soffice)") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise ValueError(f"LibreOffice nie skonwertował pliku{': ' + detail if detail else ''}") from exc

    if format_docelowy == "csv":
        results = sorted(output.glob("*.csv"), key=lambda path: path.name)
        if not results:
            raise ValueError("LibreOffice nie utworzył pliku wynikowego CSV")
        return results[0]
    result = output / f"{source.stem}.{format_docelowy}"
    if not result.is_file():
        raise ValueError(f"LibreOffice nie utworzył pliku wynikowego {format_docelowy.upper()}")
    return result


def do_pdf(sciezka: str | Path, katalog: str | Path) -> Path:
    """Konwertuje dokument tekstowy Office do PDF."""
    return _konwertuj(sciezka, katalog, "pdf")


def arkusze_csv(sciezka: str | Path, katalog: str | Path) -> list[str]:
    """Konwertuje arkusz Office do stron tekstowych z plików CSV."""
    _konwertuj(sciezka, katalog, "csv")
    files = sorted(Path(katalog).glob("*.csv"), key=lambda path: path.name)
    if not files:
        raise ValueError("LibreOffice nie utworzył pliku wynikowego CSV")
    try:
        return [path.read_text(encoding="utf-8-sig") for path in files]
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Nie można odczytać pliku CSV utworzonego przez LibreOffice: {exc}") from exc
