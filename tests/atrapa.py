"""Atrapa klienta modelu do testów bez sieci."""


class AtrapaModelu:
    def __init__(self, funkcja):
        self.funkcja = funkcja
        self.wywolania = []
        self.zwolnienia = 0

    def fragmenty(self, tekst, zachowaj, przejscie):
        self.wywolania.append((tekst, list(zachowaj), przejscie))
        return self.funkcja(tekst, zachowaj, przejscie)

    def zwolnij(self):
        self.zwolnienia += 1


def idealna(dane):
    def wybierz(tekst, _zachowaj, przejscie):
        wynik = []
        trudne = {item["napis"] for item in dane["trudne"]}
        for pozycja in dane["znika"]:
            napis, typ = pozycja["napis"], pozycja["typ"]
            if przejscie == "wykrycie" and (typ not in ("osoba", "firma") or napis in trudne):
                continue
            if napis in tekst:
                wynik.append({"tekst": napis, "typ": "osoba" if typ == "osoba" else "firma"})
            if przejscie == "bramka" and typ == "osoba":
                for wyraz in napis.split():
                    import re
                    if re.search(rf"(?<!\w){re.escape(wyraz)}(?!\w)", tekst):
                        wynik.append({"tekst": wyraz, "typ": "osoba"})
        return wynik
    return wybierz
