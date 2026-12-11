# Fikstury DOCX i XLSX

Dane zmyślone, numery z listy sprawdzonej w `tests/fikstury/generuj.py`.
Pliki powstały z `umowa.html` i `lista.csv` przez LibreOffice 26.2 (11.12.2026):

```sh
soffice --headless --convert-to 'docx:MS Word 2007 XML' umowa.html
soffice --headless --infilter='CSV:59,34,76,1' --convert-to xlsx lista.csv
```
