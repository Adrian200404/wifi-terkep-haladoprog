"""Az alaprajz: a szobák téglalapok, a méretek méterben.

Koordináták: az origó a bal felső sarok, az x jobbra, az y lefelé nő
(ugyanúgy, mint egy képen).
"""
import json
import math
from dataclasses import dataclass, field

import numpy as np

# A javasolt routerhely legalább ennyire legyen a falaktól (méter).
MIN_FALTAVOLSAG = 0.3


class AlaprajzHiba(ValueError):
    """Hibás vagy hiányos alaprajzfájl."""


@dataclass
class Szoba:
    """Egy téglalap alakú szoba."""
    nev: str
    x: float          # a bal felső sarok x koordinátája
    y: float          # a bal felső sarok y koordinátája
    szelesseg: float
    magassag: float

    def benne_van(self, px, py):
        """Igaz, ha a (px, py) pont a szobában van (a falon is)."""
        return (self.x <= px <= self.x + self.szelesseg
                and self.y <= py <= self.y + self.magassag)


@dataclass
class Nyilas:
    """Ajtó vagy ablak egy falon: a közepe, a szélessége és a fal iránya."""
    x: float
    y: float
    szelesseg: float
    fal: str            # "vizszintes" vagy "fuggoleges"
    nyilik: str = ""    # ajtónál: "fel", "le", "balra" vagy "jobbra"; üresen a program választ

    def vegpontok(self):
        """A nyílás két végpontja a falon."""
        fel = self.szelesseg / 2
        if self.fal == "vizszintes":
            return (self.x - fel, self.y), (self.x + fel, self.y)
        return (self.x, self.y - fel), (self.x, self.y + fel)


@dataclass
class Alaprajz:
    """Az épület alaprajza: méretek, szobák, ajtók, ablakok és a belőlük számolt falak."""
    nev: str
    szelesseg_m: float
    magassag_m: float
    szobak: list
    ajtok: list = field(default_factory=list)
    ablakok: list = field(default_factory=list)
    falak: list = field(default_factory=list)

    def __post_init__(self):
        """A dataclass ezt a létrehozás után hívja meg: kiszámolja a falakat."""
        # A falakat egyszer, létrehozáskor számoljuk ki a szobákból; az ajtónyílásokban nincs fal.
        self.falak = falak_szobakbol(self.szobak, self.ajtok)

    def szoba_neve(self, x, y):
        """A szoba neve, amelyben a pont van; None, ha egyikben sincs."""
        for szoba in self.szobak:
            if szoba.benne_van(x, y):
                return szoba.nev
        return None

    def falak_szama(self, rx, ry, px, py):
        """Hány falat metsz a routerből (rx, ry) a pontba (px, py) húzott egyenes.

        A px, py lehet egy szám, vagy numpy tömb is: ekkor minden pontra
        egyszerre számol. Egy fal akkor számít, ha a két szakasz metszi
        egymást (lásd szakaszok_metszik).
        """
        px = np.asarray(px, dtype=float)
        py = np.asarray(py, dtype=float)
        darab = np.zeros(px.shape, dtype=int)
        for fal in self.falak:
            darab += szakaszok_metszik((rx, ry), (px, py), fal[0], fal[1])
        return darab

    def falhoz_kozel(self, x, y):
        """Igaz, ha a pont MIN_FALTAVOLSAG-nál közelebb van egy falhoz vagy egy ajtóhoz
        (routert se a falba, se az ajtónyílásba nem teszünk)."""
        szakaszok = self.falak + [ajto.vegpontok() for ajto in self.ajtok]
        for a, b in szakaszok:
            if pont_szakasz_tavolsag((x, y), a, b) < MIN_FALTAVOLSAG:
                return True
        return False

    def szotar(self):
        """Az alaprajz szótárként, a JSON-mentéshez."""
        return {
            "nev": self.nev,
            "szelesseg_m": self.szelesseg_m,
            "magassag_m": self.magassag_m,
            "szobak": [vars(s) for s in self.szobak],
            "ajtok": [vars(a) for a in self.ajtok],
            "ablakok": [vars(a) for a in self.ablakok],
        }


def oldal(a, b, p):
    """Melyik oldalán van a P pont az A→B egyenesnek.

    Ez a vektoriális szorzat: pozitív, ha balra, negatív, ha jobbra,
    nulla, ha pont rajta van. A p lehet numpy tömbök párja is.
    """
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def szakaszok_metszik(p1, p2, q1, q2):
    """Igaz, ha a P1–P2 és a Q1–Q2 szakasz metszi egymást.

    Akkor metszik, ha a Q végpontjai a P egyenes két különböző oldalán
    vannak, ÉS a P végpontjai a Q egyenes két különböző oldalán vannak.
    """
    q_ket_oldalan = oldal(p1, p2, q1) * oldal(p1, p2, q2) < 0
    p_ket_oldalan = oldal(q1, q2, p1) * oldal(q1, q2, p2) < 0
    return q_ket_oldalan & p_ket_oldalan


def pont_szakasz_tavolsag(p, a, b):
    """A P pont távolsága az A–B szakasztól."""
    ab_x, ab_y = b[0] - a[0], b[1] - a[1]
    hossz2 = ab_x ** 2 + ab_y ** 2
    # t: hol van a P vetülete a szakaszon (0 = A, 1 = B); a szakaszon belülre szorítjuk.
    t = ((p[0] - a[0]) * ab_x + (p[1] - a[1]) * ab_y) / hossz2 if hossz2 > 0 else 0.0
    t = min(max(t, 0.0), 1.0)
    return math.hypot(p[0] - (a[0] + t * ab_x), p[1] - (a[1] + t * ab_y))


def falak_szobakbol(szobak, ajtok=()):
    """A falak listája ((x1, y1), (x2, y2)) alakban, a szobák széleiből.

    Két szomszédos szoba közös fala kétszer szerepelne (mindkét szobánál),
    ezért az egy vonalra eső, átfedő éleket egy fallá vonjuk össze.
    Az ajtónyílásokat kivágjuk a falakból: ott a jel fal nélkül megy át.
    """
    vizszintes = {}   # y -> az ezen a magasságon lévő élek [(x_kezdet, x_veg), ...]
    fuggoleges = {}   # x -> az ezen az oszlopon lévő élek [(y_kezdet, y_veg), ...]
    for s in szobak:
        for y in (s.y, s.y + s.magassag):
            vizszintes.setdefault(y, []).append((s.x, s.x + s.szelesseg))
        for x in (s.x, s.x + s.szelesseg):
            fuggoleges.setdefault(x, []).append((s.y, s.y + s.magassag))

    falak = []
    for y, elek in vizszintes.items():
        # Az ezen a vízszintes vonalon lévő ajtónyílások [(x_kezdet, x_veg), ...]
        nyilasok = [(a.x - a.szelesseg / 2, a.x + a.szelesseg / 2) for a in ajtok
                    if a.fal == "vizszintes" and abs(a.y - y) < 1e-6]
        for kezdet, veg in kivonas(osszevonas(elek), nyilasok):
            falak.append(((kezdet, y), (veg, y)))
    for x, elek in fuggoleges.items():
        nyilasok = [(a.y - a.szelesseg / 2, a.y + a.szelesseg / 2) for a in ajtok
                    if a.fal == "fuggoleges" and abs(a.x - x) < 1e-6]
        for kezdet, veg in kivonas(osszevonas(elek), nyilasok):
            falak.append(((x, kezdet), (x, veg)))
    return falak


def kivonas(szakaszok, lyukak):
    """A lyukak (ajtónyílások) kivágása a szakaszokból.

    Példa: [(0, 10)] − [(4, 5)] → [(0, 4), (5, 10)]
    """
    eredmeny = list(szakaszok)
    for lyuk_eleje, lyuk_vege in lyukak:
        maradek = []
        for kezdet, veg in eredmeny:
            if lyuk_vege <= kezdet or lyuk_eleje >= veg:
                maradek.append((kezdet, veg))         # a lyuk nem esik bele
                continue
            if kezdet < lyuk_eleje:
                maradek.append((kezdet, lyuk_eleje))  # a lyuk előtti rész
            if lyuk_vege < veg:
                maradek.append((lyuk_vege, veg))      # a lyuk utáni rész
        eredmeny = maradek
    return eredmeny


def osszevonas(szakaszok):
    """Az átfedő vagy összeérő szakaszok összevonása.

    Példa: [(0, 5), (3, 8), (10, 12)] → [(0, 8), (10, 12)]
    """
    eredmeny = []
    for kezdet, veg in sorted(szakaszok):
        if eredmeny and kezdet <= eredmeny[-1][1]:
            # Átfed az előzővel: meghosszabbítjuk az előzőt.
            eredmeny[-1] = (eredmeny[-1][0], max(eredmeny[-1][1], veg))
        else:
            eredmeny.append((kezdet, veg))
    return eredmeny


def alaprajz_szotarbol(adat):
    """Alaprajz egy szótárból (a JSON-fájl tartalmából), ellenőrzéssel."""
    try:
        szobak = [Szoba(s["nev"], float(s["x"]), float(s["y"]),
                        float(s["szelesseg"]), float(s["magassag"])) for s in adat["szobak"]]
        # Az ajtók és az ablakok nem kötelezőek.
        ajtok = [nyilas_szotarbol(a) for a in adat.get("ajtok", [])]
        ablakok = [nyilas_szotarbol(a) for a in adat.get("ablakok", [])]
        alaprajz = Alaprajz(adat["nev"], float(adat["szelesseg_m"]), float(adat["magassag_m"]),
                            szobak, ajtok, ablakok)
    except (KeyError, TypeError, ValueError) as hiba:
        raise AlaprajzHiba(f"Hiányzó vagy hibás adat az alaprajzban: {hiba}")
    # Minden szoba legyen pozitív méretű, és férjen bele az alaprajzba.
    for s in szobak:
        if s.szelesseg <= 0 or s.magassag <= 0:
            raise AlaprajzHiba(f"A(z) {s.nev} szoba mérete nem pozitív.")
        if s.x < 0 or s.y < 0 or s.x + s.szelesseg > alaprajz.szelesseg_m or s.y + s.magassag > alaprajz.magassag_m:
            raise AlaprajzHiba(f"A(z) {s.nev} szoba kilóg az alaprajzból.")
    return alaprajz


def nyilas_szotarbol(adat):
    """Egy ajtó vagy ablak a JSON-ból, pl. {"x": 2, "y": 4, "szelesseg": 0.9, "fal": "vizszintes"}."""
    if adat["fal"] not in ("vizszintes", "fuggoleges"):
        raise AlaprajzHiba(f"Ismeretlen falirány: {adat['fal']} (vizszintes vagy fuggoleges lehet).")
    return Nyilas(float(adat["x"]), float(adat["y"]), float(adat["szelesseg"]), adat["fal"],
                  adat.get("nyilik", ""))


def alaprajz_betoltese(fajlnev):
    """Alaprajz betöltése egy JSON-fájlból."""
    try:
        with open(fajlnev, encoding="utf-8") as fajl:
            adat = json.load(fajl)
    except (OSError, ValueError) as hiba:
        raise AlaprajzHiba(f"Az alaprajzfájl nem olvasható: {hiba}")
    return alaprajz_szotarbol(adat)
