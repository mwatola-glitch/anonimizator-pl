# imiona.txt - skąd i jak powstało

Źródło: dane.gov.pl, zbiór 1667 „Lista imion występujących w rejestrze PESEL”, licencja CC0 1.0.
Zasoby: 1159669 (imiona męskie, imię pierwsze, stan na 20.01.2026) i 1159670 (imiona żeńskie, imię pierwsze,
stan na 20.01.2026), pobrane 10.12.2026.

Reguła wyboru: imię z co najmniej 100 wystąpieniami, co najmniej 3 litery, same litery; zapis z wielkiej litery,
lista bez powtórzeń (3595 imion). Pokrycie populacji z rejestru: mężczyźni 98,27% (2070 imion), kobiety 98,98%
(1559 imion). Próg 100 wystąpień wybrany 10.12.2026 przy pomiarze pokrycia (99% kobiet wymaga 1593 imion,
99% mężczyzn 5125, w tym wielu imion obcych występujących kilkadziesiąt razy).

# instytucje.txt - skąd i jak powstało

311 nazw instytucji finansowych (banki, faktorzy, leasing, agencje rozwoju, ubezpieczyciele, fundusze) z bazy produktów
finansowych Finansujemy.pl: pole `instytucja` w plikach `_institution.md` (wygenerowane 15.08.2026 z tabeli
`products.institutions`), odczyt 13.12.2026. Jedna nazwa w wierszu, bez zmian. Nazwy z listy oraz nazwy zawierające słowo
„bank”, „faktoring”, „factoring” albo „leasing” zostają w tekście domyślnie (decyzja z 13.12.2026: nazwa faktora i banku
jest potrzebna do odczytu warunków umowy).
