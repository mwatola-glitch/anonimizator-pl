"""Fikcyjna lista odbiorców z tabelą, w której nazwa firmy i forma prawna łamią się w komórce (jak w PDF-ach faktorów).

Uruchomienie: uv run --with reportlab python generuj_pdf.py <plik.pdf>. Numery NIP sprawdzone w GUS BIR 11.12.2026 (brak podmiotu)."""
import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

pdfmetrics.registerFont(TTFont("DejaVu", "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf"))
styl = ParagraphStyle("t", fontName="DejaVu", fontSize=8, leading=10)
WIERSZE = [
    ("1", "GRYSBET SPÓŁKA AKCYJNA", "1110002213", "500000 PLN", "60 dni"),
    ("2", "ZIELONE ŁANY SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ", "1110002236", "300000 PLN", "60 dni"),
    ("3", "„FARMA ZIELONY KŁOS” SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ", "1110002259", "300000 PLN", "45 dni"),
    ("4", "PRZEDSIĘBIORSTWO USŁUGOWO-HANDLOWE „TRANSBAŁT” SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ", "1110003336", "500000 PLN", "60 dni"),
    ("5", "DREWLINEX ZESPÓŁ TARTAKÓW KALISZ SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ", "1110003342", "3000000 PLN", "90 dni"),
]
dane = [[Paragraph(x, styl) for x in ("Lp.", "Nazwa odbiorcy", "NIP", "Limit", "Termin płatności")]]
dane += [[Paragraph(x, styl) for x in w] for w in WIERSZE]
doc = SimpleDocTemplate(sys.argv[1], pagesize=A4, title="lista", author="anonimizator-pl")
doc.build([Paragraph("Lista odbiorców do umowy FT/2026/05/0457", styl), Paragraph("Data wygenerowania dokumentu: 2026-10-02", styl), Spacer(1, 8),
           Table(dane, colWidths=[25, 125, 70, 45, 60], style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))])
