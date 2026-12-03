"""A teljes Word-dokumentáció előállítása a markdown-fájlokból.

Futtatás a repó gyökeréből:  python eszkozok/word_dokumentacio/word_jelentes.py
Kimenet: dokumentacio/Wifi_Terkep_teljes_dokumentacio.docx (a --pdf kapcsolóval PDF is).
A tartalomjegyzéket, az ábrajegyzéket és a táblázatjegyzéket a Word frissíti (COM).
"""
import os
import re
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

FORRAS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(FORRAS, "..", ".."))
KIMENET = os.path.join(REPO, "dokumentacio", "Wifi_Terkep_teljes_dokumentacio.docx")

SOTET = RGBColor(0x0E, 0x1A, 0x2B)
KEK = RGBColor(0x2F, 0x6F, 0xB5)
SZURKE = RGBColor(0x5A, 0x64, 0x72)
BETU = "Calibri"
KOD_BETU = "Consolas"


# ---------------------------------------------------------------- segédek
def arnyek(elem, szin):
    """Háttérszín egy cellának vagy bekezdésnek (w:shd)."""
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), szin)
    elem.append(shd)


def mezo(bekezdes, utasitas, helyorzo=""):
    """Word-mező (pl. TOC, SEQ, PAGE) beszúrása egy bekezdésbe."""
    def fld(tipus):
        r = OxmlElement("w:r")
        f = OxmlElement("w:fldChar")
        f.set(qn("w:fldCharType"), tipus)
        if tipus == "begin":
            f.set(qn("w:dirty"), "true")
        r.append(f)
        return r

    p = bekezdes._p
    p.append(fld("begin"))
    r = OxmlElement("w:r")
    t = OxmlElement("w:instrText")
    t.set(qn("xml:space"), "preserve")
    t.text = f" {utasitas} "
    r.append(t)
    p.append(r)
    p.append(fld("separate"))
    run = bekezdes.add_run(helyorzo)
    p.append(fld("end"))
    return run


def sor_ne_torjon(sor):
    trPr = sor._tr.get_or_add_trPr()
    e = OxmlElement("w:cantSplit")
    trPr.append(e)


def fejlec_ismetles(sor):
    trPr = sor._tr.get_or_add_trPr()
    e = OxmlElement("w:tblHeader")
    trPr.append(e)


INLINE = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*\s][^*]*\*|\[[^\]]+\]\([^)]+\))")


def szoveg(bekezdes, text, meret=None, szin=None, felkover=False):
    """Markdown soron belüli jelölések: `kód`, **félkövér**, *dőlt*, [link](url)."""
    for darab in INLINE.split(text):
        if not darab:
            continue
        if darab.startswith("`"):
            r = bekezdes.add_run(darab[1:-1])
            r.font.name = KOD_BETU
            r.font.size = Pt(9.5)
            r.font.color.rgb = RGBColor(0xB0, 0x3A, 0x2E)
        elif darab.startswith("**"):
            r = bekezdes.add_run(darab[2:-2])
            r.bold = True
        elif darab.startswith("*") and len(darab) > 2:
            r = bekezdes.add_run(darab[1:-1])
            r.italic = True
        elif darab.startswith("["):
            m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", darab)
            r = bekezdes.add_run(m.group(1))
            r.font.color.rgb = KEK
            r.underline = True
            if m.group(2).startswith("http") and m.group(2) != m.group(1):
                bekezdes.add_run(f" ({m.group(2)})").font.size = Pt(9)
        else:
            r = bekezdes.add_run(darab)
        if meret:
            r.font.size = Pt(meret)
        if szin:
            r.font.color.rgb = szin
        if felkover:
            r.bold = True


# ---------------------------------------------------------------- stílusok
def stilusok(doc):
    st = doc.styles
    alap = st["Normal"]
    alap.font.name = BETU
    alap.font.size = Pt(11)
    alap.element.rPr.rFonts.set(qn("w:eastAsia"), BETU)
    alap.paragraph_format.space_after = Pt(6)
    alap.paragraph_format.line_spacing = 1.15

    for nev, meret, szin, elotte, utana in [("Heading 1", 20, SOTET, 0, 14),
                                             ("Heading 2", 14, KEK, 16, 6),
                                             ("Heading 3", 12, SOTET, 12, 4)]:
        s = st[nev]
        s.font.name = BETU
        s.font.size = Pt(meret)
        s.font.bold = True
        s.font.color.rgb = szin
        rf = s.element.rPr.rFonts
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            if rf.get(qn(a)) is not None:
                del rf.attrib[qn(a)]
        rf.set(qn("w:ascii"), BETU)
        rf.set(qn("w:hAnsi"), BETU)
        s.paragraph_format.space_before = Pt(elotte)
        s.paragraph_format.space_after = Pt(utana)
        s.paragraph_format.keep_with_next = True
    st["Heading 1"].paragraph_format.page_break_before = True
    # alsó vonal a fejezetcímek alatt
    pPr = st["Heading 1"].element.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    for k, v in (("w:val", "single"), ("w:sz", "8"), ("w:space", "4"), ("w:color", "4C9BE8")):
        b.set(qn(k), v)
    bdr.append(b)
    pPr.append(bdr)

    c = st["Caption"]
    c.font.name = BETU
    c.font.size = Pt(9.5)
    c.font.italic = False
    c.font.bold = False
    c.font.color.rgb = SZURKE
    c.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_after = Pt(12)

    for nev in ("TOC 1", "TOC 2", "TOC 3", "Table of Figures"):
        try:
            s = st[nev]
        except KeyError:
            from docx.enum.style import WD_STYLE_TYPE
            s = st.add_style(nev, WD_STYLE_TYPE.PARAGRAPH)
            s.base_style = st["Normal"]
        s.font.name = BETU
        s.paragraph_format.space_after = Pt(3)
    st["TOC 1"].font.bold = True


# ---------------------------------------------------------------- md feldolgozás
class Iro:
    """A markdown blokkjait Word-elemekké alakítja, és számozza a fejezeteket."""

    def __init__(self, doc):
        self.doc = doc
        self.szamlalo = [0, 0, 0]
        self.szamozott = True
        self.cim = ""            # az aktuális (al)fejezet címe, a táblázatcímhez
        self.elozo_bek = ""      # az előző bekezdés szövege, a táblázatcímhez

    # ---- címek
    def cimsor(self, szint, text, szamozott=None):
        text = re.sub(r"^\d+(\.\d+)*\.?\s+", "", text.strip())
        sz = self.szamozott if szamozott is None else szamozott
        if sz:
            self.szamlalo[szint - 1] += 1
            for i in range(szint, 3):
                self.szamlalo[i] = 0
            elotag = ".".join(str(n) for n in self.szamlalo[:szint]) + ". "
        else:
            elotag = ""
        h = self.doc.add_heading(level=szint)
        szoveg(h, elotag + text)
        self.cim = re.sub(r"[`*]", "", text)
        self.elozo_bek = ""

    # ---- ábra
    def abra(self, alt, utvonal):
        if not os.path.exists(utvonal):
            print("HIÁNYZÓ KÉP:", utvonal)
            return
        w, h = Image.open(utvonal).size
        szel = 15.5
        if h / w * szel > 11:
            szel = 11 * w / h
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(6)
        p.add_run().add_picture(utvonal, width=Cm(szel))
        cap = self.doc.add_paragraph(style="Caption")
        mezo(cap, r"SEQ abra \* ARABIC", "1")
        cap.add_run(". ábra – ")
        szoveg(cap, alt)

    # ---- táblázat
    def tablazat(self, sorok):
        cimke = self.cim
        if self.elozo_bek.endswith(":") and len(self.elozo_bek) < 90:
            cimke = self.elozo_bek[:-1]
        cimke = re.sub(r"[`*]", "", cimke)
        cap = self.doc.add_paragraph(style="Caption")
        cap.paragraph_format.keep_with_next = True
        cap.paragraph_format.space_before = Pt(6)
        cap.paragraph_format.space_after = Pt(4)
        mezo(cap, r"SEQ tablazat \* ARABIC", "1")
        cap.add_run(". táblázat – " + cimke[0].upper() + cimke[1:])

        cellak = [[c.strip() for c in s.strip().strip("|").split("|")] for s in sorok]
        cellak = [c for i, c in enumerate(cellak) if i != 1]   # az elválasztó sor
        n = max(len(c) for c in cellak)
        t = self.doc.add_table(rows=len(cellak), cols=n)
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        # oszlopszélesség a tartalom hossza szerint (16,4 cm a szedéstükör)
        suly = [max(6, min(55, max(len(re.sub(r"[`*]", "", s[j])) if j < len(s) else 0
                                  for s in cellak))) for j in range(n)]
        szelesseg = [Cm(16.4 * w / sum(suly)) for w in suly]
        t.autofit = False
        for i, sor in enumerate(cellak):
            for j in range(n):
                t.cell(i, j).width = szelesseg[j]
            sor_ne_torjon(t.rows[i])
            if i == 0:
                fejlec_ismetles(t.rows[0])
            for j in range(n):
                cella = t.cell(i, j)
                p = cella.paragraphs[0]
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.line_spacing = 1.0
                if i == 0:
                    arnyek(cella._tc.get_or_add_tcPr(), "0E1A2B")
                    szoveg(p, sor[j] if j < len(sor) else "", 9.5, RGBColor(255, 255, 255), True)
                else:
                    if i % 2 == 0:
                        arnyek(cella._tc.get_or_add_tcPr(), "EEF3F9")
                    szoveg(p, sor[j] if j < len(sor) else "", 9.5)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)
        self.elozo_bek = ""

    # ---- kódblokk
    def kod(self, sorok):
        t = self.doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        cella = t.cell(0, 0)
        arnyek(cella._tc.get_or_add_tcPr(), "F2F4F7")
        p = cella.paragraphs[0]
        for i, s in enumerate(sorok):
            r = p.add_run(s)
            r.font.name = KOD_BETU
            r.font.size = Pt(9)
            if i < len(sorok) - 1:
                r.add_break()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        sor_ne_torjon(t.rows[0])
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    # ---- egy markdown-fájl
    def fajl(self, utvonal, kihagy_cim=False, szint_eltolas=0, atnevez=None,
             szakaszok=None):
        """szakaszok: ha meg van adva, csak ezek a ## fejezetek (sorszám alapján) kellenek."""
        mappa = os.path.dirname(utvonal)
        sorok = open(utvonal, encoding="utf-8").read().splitlines()
        i = 0
        bek = []
        aktiv = szakaszok is None
        h2_sorszam = 0

        def bek_lezar():
            if bek:
                text = " ".join(s.strip() for s in bek)
                p = self.doc.add_paragraph()
                p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                szoveg(p, text)
                self.elozo_bek = text
                bek.clear()

        while i < len(sorok):
            s = sorok[i]
            m = re.match(r"^(#{1,4})\s+(.*)", s)
            if m:
                bek_lezar()
                szint = len(m.group(1))
                if szint == 1 and kihagy_cim:
                    i += 1
                    # a cím utáni "Készítette" sor kihagyása
                    while i < len(sorok) and (not sorok[i].strip() or sorok[i].startswith("Készítette")):
                        i += 1
                    continue
                if szint == 2 and szakaszok is not None:
                    h2_sorszam += 1
                    aktiv = h2_sorszam in szakaszok
                if aktiv:
                    cel = max(1, min(3, szint + szint_eltolas))
                    text = m.group(2)
                    if atnevez and text in atnevez:
                        text = atnevez[text]
                    self.cimsor(cel, text)
                i += 1
                continue
            if not aktiv:
                i += 1
                continue
            if s.startswith("```"):
                bek_lezar()
                kod = []
                i += 1
                while i < len(sorok) and not sorok[i].startswith("```"):
                    kod.append(sorok[i])
                    i += 1
                self.kod(kod)
                i += 1
                continue
            m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", s.strip())
            if m:
                bek_lezar()
                self.abra(m.group(1), os.path.normpath(os.path.join(mappa, m.group(2))))
                i += 1
                continue
            if s.startswith("|"):
                bek_lezar()
                tabla = []
                while i < len(sorok) and sorok[i].startswith("|"):
                    tabla.append(sorok[i])
                    i += 1
                self.tablazat(tabla)
                continue
            m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)", s)
            if m:
                bek_lezar()
                behuz = len(m.group(1))
                jel = m.group(2)
                text = m.group(3)
                i += 1
                # folytatósorok
                while i < len(sorok) and sorok[i].startswith(" " * (behuz + 2)) and \
                        not re.match(r"^\s*([-*]|\d+\.)\s+", sorok[i]) and sorok[i].strip():
                    text += " " + sorok[i].strip()
                    i += 1
                if jel in "-*":
                    p = self.doc.add_paragraph(style="List Bullet 2" if behuz >= 2 else "List Bullet")
                    cb = re.match(r"^\[([ xX])\]\s+(.*)", text)
                    if cb:
                        p.add_run("☑ " if cb.group(1) != " " else "☐ ")
                        text = cb.group(2)
                else:
                    p = self.doc.add_paragraph()
                    p.paragraph_format.left_indent = Cm(0.9 + (0.6 if behuz else 0))
                    p.paragraph_format.first_line_indent = Cm(-0.6)
                    p.add_run(jel + " ")
                p.paragraph_format.space_after = Pt(3)
                szoveg(p, text)
                continue
            if not s.strip() or s.strip() == "---":
                bek_lezar()
                i += 1
                continue
            bek.append(s)
            i += 1
        bek_lezar()


# ---------------------------------------------------------------- borító, jegyzékek
def borito(doc):
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(os.path.join(REPO, "wifiterkep", "kepek", "logo.png"), width=Cm(3.2))
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Wi-Fi Térkép")
    r.font.size = Pt(40)
    r.bold = True
    r.font.color.rgb = SOTET
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Wifi-jelerősség mérése, hőtérkép és routerhely-tervezés\n"
                  "gépi tanulással betanított terjedési modellel")
    r.font.size = Pt(14)
    r.font.color.rgb = KEK
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    p.add_run().add_picture(os.path.join(REPO, "eredmenyek", "hoterkep_modell.png"), width=Cm(11))
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(24)
    r = p.add_run("Féléves projekt – teljes dokumentáció")
    r.font.size = Pt(13)
    r.bold = True
    for sor in ("Készítette: Dancsák Adrián Attila (RKMQ3A)",
                "Tárgy: Haladó Programozás",
                "Oktató: Gurka Dezsőné Dr. Csizmás Edit",
                "2026. december"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(sor)
        r.font.size = Pt(12)
        r.font.color.rgb = SZURKE


def jegyzek_cim(doc, text, uj_oldal=True):
    p = doc.add_paragraph()
    p.paragraph_format.page_break_before = uj_oldal
    p.paragraph_format.space_before = Pt(0 if uj_oldal else 18)
    p.paragraph_format.space_after = Pt(12)
    r = p.add_run(text)
    r.font.size = Pt(20)
    r.bold = True
    r.font.color.rgb = SOTET


def jegyzekek(doc):
    jegyzek_cim(doc, "Tartalomjegyzék")
    mezo(doc.add_paragraph(), r'TOC \o "1-2" \h \z \u', "(A Word frissíti: F9)")
    jegyzek_cim(doc, "Ábrajegyzék")
    mezo(doc.add_paragraph(), r'TOC \h \z \c "abra"', "(A Word frissíti: F9)")
    jegyzek_cim(doc, "Táblázatjegyzék", uj_oldal=False)
    mezo(doc.add_paragraph(), r'TOC \h \z \c "tablazat"', "(A Word frissíti: F9)")


def fejlec_lablec(doc):
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.left_margin = sec.right_margin = Cm(2.3)
    sec.top_margin = sec.bottom_margin = Cm(2.2)
    sec.different_first_page_header_footer = True
    p = sec.header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p.add_run("Wi-Fi Térkép · Dancsák Adrián Attila (RKMQ3A)")
    r.font.size = Pt(9)
    r.font.color.rgb = SZURKE
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = mezo(p, "PAGE", "1")
    run.font.size = Pt(9)


# ---------------------------------------------------------------- fő program
def keszit():
    doc = Document()
    stilusok(doc)
    fejlec_lablec(doc)
    borito(doc)
    jegyzekek(doc)

    iro = Iro(doc)
    dok = os.path.join(REPO, "DOKUMENTACIO.md")
    iro.fajl(os.path.join(FORRAS, "bevezetes.md"))
    # DOKUMENTACIO.md: 2–6. fejezet (az 1. a bevezetésben van), ## → 1. szint
    iro.fajl(dok, kihagy_cim=True, szint_eltolas=-1, szakaszok={2, 3, 4, 5, 6})
    iro.fajl(os.path.join(REPO, "AI_USAGE.md"), szint_eltolas=0,
             atnevez={"MI-eszközök használata": "Az MI-eszközök használata"})
    iro.fajl(os.path.join(FORRAS, "osszefoglalas.md"))
    # függelékek: számozás nélkül, saját betűjellel
    iro.szamozott = False
    iro.fajl(dok, kihagy_cim=True, szint_eltolas=-1, szakaszok={7, 8},
             atnevez={"7. Függvények modulonként": "A. függelék: Függvények modulonként",
                      "8. A `modell.py` sorról sorra": "B. függelék: A `modell.py` sorról sorra"})

    doc.save(KIMENET)
    print("Mentve:", KIMENET)
    return KIMENET


def word_frissites(utvonal, pdf_is=False):
    """Word COM: mezők és jegyzékek frissítése, kérésre PDF-export."""
    try:
        import win32com.client
    except ImportError:
        print("Nincs pywin32: a jegyzékeket a Wordben F9-cel lehet frissíteni.")
        return
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        d = word.Documents.Open(utvonal)
        d.Fields.Update()
        for _ in range(2):
            d.Repaginate()
            for t in d.TablesOfContents:
                t.Update()
            for t in d.TablesOfFigures:
                t.Update()
        d.Save()
        if pdf_is:
            pdf = os.path.splitext(utvonal)[0] + ".pdf"
            d.ExportAsFixedFormat(pdf, 17, CreateBookmarks=1)
            print("PDF:", pdf)
        d.Close(False)
    finally:
        word.Quit()


if __name__ == "__main__":
    kimenet = keszit()
    if "--nincs-word" not in sys.argv:
        word_frissites(kimenet, "--pdf" in sys.argv)
