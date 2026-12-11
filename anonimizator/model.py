"""Klient lokalnej Ollamy; odpowiedź jest wyłącznie listą wskazanych tekstów."""

import json
from typing import Protocol
from urllib import error, request
from urllib.parse import urlsplit


class BladModelu(Exception):
    """Połączenie, odpowiedź HTTP lub JSON modelu są niepoprawne."""


class KlientModelu(Protocol):
    def fragmenty(self, tekst: str, zachowaj: list[str], przejscie: str) -> list[dict]: ...
    def zwolnij(self) -> None: ...


def sprawdz_url(url: str) -> bool:
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("Adres Ollamy musi wskazywać host lokalny")
    return True


class OllamaKlient:
    def __init__(self, url: str, model: str, limit_czasu: int = 300):
        sprawdz_url(url)
        self.url = url.rstrip("/")
        self.model = model
        # Limit 300 s: pomiar 10.12.2026 dał 13-17 s na dokument dwustronicowy, więc limit zostawia zapas.
        self.limit_czasu = limit_czasu

    def _post(self, payload: dict) -> dict:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = request.Request(self.url + "/api/chat", data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with request.urlopen(req, timeout=self.limit_czasu) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (error.URLError, error.HTTPError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BladModelu("Błąd połączenia lub odpowiedzi Ollamy") from exc
        if not isinstance(result, dict):
            raise BladModelu("Odpowiedź Ollamy nie jest obiektem JSON")
        return result

    @staticmethod
    def _schemat() -> dict:
        return {
            "type": "object",
            "properties": {
                "fragmenty": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "tekst": {"type": "string"},
                            "typ": {"type": "string", "enum": ["osoba", "firma", "adres", "identyfikator", "rachunek", "kontakt", "numer_umowy"]},
                        },
                        "required": ["tekst", "typ"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["fragmenty"],
            "additionalProperties": False,
        }

    def _prompt(self, zachowaj: list[str]) -> str:
        factor = ", ".join(zachowaj)
        return ("Jesteś narzędziem do anonimizacji dokumentów finansowych. Nie przepisuj tekstu. Wypisz WYŁĄCZNIE fragmenty, które trzeba usunąć, DOSŁOWNIE tak, jak stoją w tekście (z tą samą odmianą, wielkością liter i znakami): imiona i nazwiska osób (każda forma odmiany osobno), nazwy firm klienta i jego odbiorców (z formą prawną), adresy, NIP, KRS, REGON, PESEL, numery rachunków, telefony, e-maile, numery umów. NIE wypisuj: nazw " + factor + ", kwot, procentów, stawek, okresów, dat, nazw stanowisk.")

    def fragmenty(self, tekst: str, zachowaj: list[str], przejscie: str) -> list[dict]:
        del przejscie
        user = self._prompt(zachowaj) + '\n"""' + tekst + '"""'
        # temperature 0 dla powtarzalności, num_ctx 8192 jak przy pomiarze 10.12.2026,
        # keep_alive 30 s, żeby model nie zajmował pamięci karty dłużej, niż trzeba.
        payload = {"model": self.model, "stream": False, "think": False, "format": self._schemat(), "keep_alive": "30s", "options": {"temperature": 0, "num_ctx": 8192}, "messages": [{"role": "user", "content": user}]}
        result = self._post(payload)
        try:
            content = result["message"]["content"]
            parsed = json.loads(content)
            fragments = parsed["fragmenty"]
            if not isinstance(fragments, list) or any(not isinstance(x, dict) or not isinstance(x.get("tekst"), str) or x.get("typ") not in self._schemat()["properties"]["fragmenty"]["items"]["properties"]["typ"]["enum"] for x in fragments):
                raise ValueError("Niepoprawne fragmenty")
            return fragments
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise BladModelu("Odpowiedź Ollamy nie zawiera poprawnego JSON fragmentów") from exc

    def zwolnij(self) -> None:
        # Jedno żądanie z keep_alive=0 zwalnia pamięć karty po zakończeniu pracy.
        payload = {"model": self.model, "stream": False, "think": False, "keep_alive": 0, "messages": [{"role": "user", "content": ""}]}
        self._post(payload)
