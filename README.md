# anonimizator-pl

Lokalna anonimizacja polskich dokumentów finansowych (umowy, oferty, decyzje kredytowe i faktoringowe, listy odbiorców, maile) przed wysłaniem ich do zewnętrznego modelu językowego. Narzędzie usuwa dane osób i firm, a zostawia kwoty, stawki, okresy, daty i nazwy wskazane do zachowania. Cała praca odbywa się na Twoim komputerze: model działa przez Ollamę pod adresem lokalnym, a narzędzie odmawia połączenia z innym adresem.

Narzędzie nie przepisuje dokumentu. Model tylko wskazuje fragmenty do usunięcia, a podmiany robi kod, więc tekst poza zamienionymi fragmentami zostaje bez zmian.

## Jak działa

1. **Reguły z sumami kontrolnymi:** NIP, PESEL, REGON (9 i 14 cyfr), rachunek IBAN, zagraniczny numer VAT, KRS, numer księgi wieczystej (KW), telefon, e-mail, adres, numer umowy.
2. **Osoby bez modelu:** lista 3595 imion z rejestru PESEL (`dane/imiona.txt`, źródło w `dane/ZRODLO.md`) z odmianą nazwisk, ruchomym „e” i zwrotami („Pani”, „p.”).
3. **Firmy bez modelu:** nazwa przed formą prawną (polską i zagraniczną), po słowie typu „Spółdzielnia” czy „PPHU” oraz napis rozstrzelony zawierający formę prawną albo wykryty alias. Nazwy instytucji finansowych (lista `dane/instytucje.txt` oraz nazwy ze słowem bank, faktoring, factoring, leasing), rejestrów i urzędów zostają w tekście.
4. **Model lokalny** (domyślnie `qwen3.5:9b`): wskazuje to, czego reguły nie znają, na przykład firmę bez formy prawnej.
5. **Bramka:** sprawdza wynik regułami, warstwą bez modelu i drugim przejściem modelu, w tym pozostawione napisy rozstrzelone, a do tego, czy kwoty, stawki, okresy, daty i nazwy z `--zachowaj` są nietknięte. Gdy coś zostało, wynik nie powstaje (kod 3).

Wyniki pomiarów: `docs/pomiar-2026-12-10.md`.

## Wymagania

- Python 3.12 (na nim działają testy); kod używa tylko biblioteki standardowej, a testy potrzebują `pytest`;
- `pdftotext` i `pdfinfo` z pakietu `poppler-utils`;
- LibreOffice (`soffice`) jest opcjonalny; jest potrzebny tylko dla plików `.docx`, `.doc`, `.odt`, `.rtf`, `.xlsx`, `.xls` i `.ods`;
- [Ollama](https://ollama.com) z modelem: `ollama pull qwen3.5:9b`.

## Uruchomienie

```sh
python3 anonimizuj.py umowa.pdf --wyjscie wynik --zachowaj "Faktoria Testowa S.A."
```

Obsługiwane rozszerzenia: `.pdf`, `.txt`, `.docx`, `.doc`, `.odt`, `.rtf`, `.xlsx`, `.xls` i `.ods`.

Opcje: `--model`, `--ollama`, `--naprawy`, `--zachowaj` (można podać wielokrotnie), `--usun` (można podać wielokrotnie; podaj nazwy, które mają zniknąć zawsze, np. nazwę klienta znaną z formularza) i `--slad`. Model i adres można ustawić zmiennymi `ANONIMIZATOR_MODEL` oraz `ANONIMIZATOR_OLLAMA`.

Sukces tworzy `strony.txt` i `raport.json` w katalogu wyjściowym. Raport nie zawiera usuniętych wartości. Plik śladu (`--slad`) zawiera oryginały zamian i jest zapisywany atomowo z prawami `0600`. Gdy bramka nie przejdzie, zapisany zostaje sam raport, bez `strony.txt`.

Do testów można ustawić `ANONIMIZATOR_ATRAPA` na ścieżkę pliku JSON z listą obiektów `{"tekst":"...","typ":"firma"}`. Atrapa zwraca tylko pozycje, których tekst występuje dosłownie w danym fragmencie, i nie łączy się z Ollamą.

## Przywracanie oryginałów

```sh
python3 przywroc.py odpowiedz.txt --slad slad.json --wyjscie wynik.txt
```

- Dla osoby wybierana jest najkrótsza forma z wpisów śladu zawierających wyraz będący imieniem z listy PESEL; przy remisie zachowana jest kolejność wpisów. Gdy nie ma takiego wpisu, używana jest pierwsza forma. Firma wraca do oryginału z pierwszego wpisu śladu dla tego tokenu.
- Token wspólny, taki jak `[NIP]` lub `[PESEL]`, wraca tylko wtedy, gdy wszystkie jego wpisy śladu mają ten sam oryginał po ujednoliceniu białych znaków; gdy ślad zawiera kilka wartości, token zostaje.
- Podmieniane są wszystkie dokładne wystąpienia tokenów ujętych w nawiasy, a dłuższe tokeny są dopasowywane przed krótszymi.
- Token rozpoznany w tekście, ale nieobecny w śladzie, pozostaje bez zmian.

Opcja `--odmiana` używa lokalnego modelu do dobrania formy osoby do zdania. Przyjmowana jest tylko forma z taką samą liczbą wyrazów i tymi samymi rdzeniami co forma podstawowa, bez cyfr ani nawiasów; pozostałe odpowiedzi modelu są odrzucane na rzecz formy podstawowej. Przy błędzie modelu program zwraca kod 4 i nie zapisuje pliku wynikowego. Model i adres Ollamy można ustawić zmiennymi `ANONIMIZATOR_MODEL` oraz `ANONIMIZATOR_OLLAMA`; do testów `ANONIMIZATOR_ATRAPA_ODMIANY` wskazuje plik JSON z listą obiektów `{"nazwa":"...","forma":"..."}`. Domyślny model odmiany to Bielik 11B (`ANONIMIZATOR_MODEL_ODMIANY` albo `--model` zmienia go); pomiar w `docs/pomiar-2026-12-10.md`, sekcja o przywracaniu.

Kody wyjścia: `0` oznacza, że w wyniku nie zostały niejednoznaczne ani nieznane tokeny; `2` oznacza błąd pliku lub śladu; `3` oznacza, że w zapisanym wyniku został token niejednoznaczny albo nieznany.

## Kody wyjścia

- `0` anonimizacja zakończona i bramka zaliczona
- `2` błąd użycia, pliku albo nielokalny adres Ollamy
- `3` bramka wykryła problem; `strony.txt` nie powstaje
- `4` błąd połączenia albo odpowiedzi Ollamy
- `5` PDF nie ma warstwy tekstowej

## Testy i ocena

```sh
python3 -m pytest -q tests
python3 ocena.py tests/fikstury/dokumenty --bez-modelu
python3 ocena.py tests/fikstury/dokumenty --model qwen3.5:9b
```

`ocena.py` liczy na fikcyjnych dokumentach wycieki (wrażliwy napis obecny w wyniku, który przeszedł bramkę), szkody (brak kwoty, stawki, okresu, daty albo zachowanej nazwy) i zatrzymania przez bramkę. Testy i ocena bez modelu uruchamiają się na GitHubie przy każdej zmianie; ocena z modelem wymaga Ollamy i działa lokalnie.

## Ograniczenia

- Brak OCR: skan bez warstwy tekstu kończy się kodem 5.
- Narzędzie nie anonimizuje elementów graficznych ani metadanych PDF.
- Znane luki (pomiar 12.12.2026, `docs/pomiar-2026-12-10.md`): nazwa firmy bez formy prawnej poza nagłówkiem działalności (nazwę klienta znaną z góry podaj w `--usun`), imię spoza listy PESEL poza tabelą z nagłówkiem „Imię”, samo nazwisko bez imienia, słowa roli ani zwrotu, telefon komórkowy bez etykiety, adresy i numery rejestrów zagranicznych. Te przypadki domyka tylko model; bez modelu (sama warstwa reguł) wycieki zostały w 6-7 z 40 prawdziwych dokumentów.
- Szybkość zależy od karty graficznej: na 16 GB pamięci dokument zajmuje zwykle od kilkunastu sekund do kilkunastu minut; gdy pamięć karty zajmują inne programy, Ollama przenosi część modelu na procesor i jeden dokument trwał w pomiarze 3,7 h.
- Wynik przed wysłaniem warto przejrzeć: bramka zmniejsza ryzyko wycieku, ale go nie wyklucza.

## Jak pomóc

Każda poprawka zaczyna się od przypadku, w którym coś przeciekło albo zostało niepotrzebnie zamienione:

1. Zgłoszenie opisuje przypadek tekstem **zmyślonym** na wzór prawdziwego. Nigdy nie wklejaj prawdziwego dokumentu ani jego fragmentu: zgłoszenia są publiczne.
2. Przypadek trafia do testów jako czerwony test (osobny commit), potem przychodzi poprawka, która go zazielenia.
3. Nowe fikcyjne dokumenty dodaje się przez `tests/fikstury/generuj.py`; zasady doboru numerów opisuje komentarz w tym pliku.

Zestawy kontrolne, których nie używa się do poprawek, trzymamy poza repozytorium: gdyby były jawne, poprawki dopasowywałyby się do nich i zestawy przestałyby cokolwiek mierzyć. Wyniki na tych zestawach publikujemy w `docs/`.

## Licencja

Kod: MIT (`LICENSE`). Lista imion: dane.gov.pl, licencja CC0 1.0 (`dane/ZRODLO.md`).
