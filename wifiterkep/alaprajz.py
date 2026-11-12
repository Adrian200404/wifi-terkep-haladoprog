"""Alaprajz: szobák téglalapként, a falak a szobák széleiből keletkeznek.

Koordináta-rendszer: méterben, az origó a bal felső sarok, x jobbra, y lefelé
nő (mint a képeken), így a háttérkép és a hőtérkép ugyanabban a rendszerben van.

A falak száma a terjedési modellhez kell: a jel minden falon áthaladva
gyengül, ezért megszámoljuk, hány falat metsz a router és a pont közti szakasz.
"""

import json
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

TURES = 1e-6  # lebegőpontos összehasonlítások tűréshatára (méter)


class AlaprajzHiba(Exception):
    """Hibás, hiányos vagy nem olvasható alaprajz-leírás."""


@dataclass(frozen=True)
class Szoba:
    """Téglalap alakú helyiség; (x, y) a bal felső sarka, minden méretben."""

    nev: str
    x: float
    y: float
    szelesseg: float
    magassag: float

    def tartalmazza(self, px: float, py: float) -> bool:
        """Igaz, ha a (px, py) pont a szobán belül vagy a falán van."""
        return (self.x - TURES <= px <= self.x + self.szelesseg + TURES
                and self.y - TURES <= py <= self.y + self.magassag + TURES)

    @property
    def kozeppont(self) -> tuple[float, float]:
        return (self.x + self.szelesseg / 2, self.y + self.magassag / 2)


@dataclass(frozen=True)
class Fal:
    """Falszakasz a két végpontjával."""

    x1: float
    y1: float
    x2: float
    y2: float


def _intervallumok_osszevonasa(szakaszok: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Az átfedő vagy érintkező [kezdet, vég] intervallumokat összevonja.

    Kezdőpont szerint rendezünk, majd balról jobbra haladva mindig az utolsó
    összevont intervallumot bővítjük, amíg a következő hozzáér.
    """
    rendezett = sorted(szakaszok)
    eredmeny = [list(rendezett[0])]
    for kezd, veg in rendezett[1:]:
        if kezd <= eredmeny[-1][1] + TURES:
            eredmeny[-1][1] = max(eredmeny[-1][1], veg)
        else:
            eredmeny.append([kezd, veg])
    return [(kezd, veg) for kezd, veg in eredmeny]


def falak_szobakbol(szobak: list[Szoba]) -> list[Fal]:
    """A szobák éleiből falakat készít úgy, hogy a közös fal csak egyszer szerepeljen.

    1. Minden szoba négy élét vízszintes vagy függőleges szakaszként felvesszük.
    2. Az egy egyenesre eső éleket csoportosítjuk (pl. minden y = 4 m-es vízszintes él).
    3. Csoporton belül az átfedő szakaszokat összevonjuk.
    Ha ezt nem tennénk, két szomszédos szoba közös fala kétszer számítana.
    """
    vizszintes = defaultdict(list)  # y → [(x_kezd, x_vég), ...]
    fuggoleges = defaultdict(list)  # x → [(y_kezd, y_vég), ...]
    for s in szobak:
        x0, y0, x1, y1 = s.x, s.y, s.x + s.szelesseg, s.y + s.magassag
        vizszintes[round(y0, 3)] += [(x0, x1)]
        vizszintes[round(y1, 3)] += [(x0, x1)]
        fuggoleges[round(x0, 3)] += [(y0, y1)]
        fuggoleges[round(x1, 3)] += [(y0, y1)]

    falak = []
    for y, szakaszok in vizszintes.items():
        falak += [Fal(a, y, b, y) for a, b in _intervallumok_osszevonasa(szakaszok)]
    for x, szakaszok in fuggoleges.items():
        falak += [Fal(x, a, x, b) for a, b in _intervallumok_osszevonasa(szakaszok)]
    return falak


def _irany(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Vektoriális szorzat: > 0, ha c az a→b egyenestől balra van, < 0, ha jobbra, 0, ha rajta."""
    return ((b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1])
            - (b[..., 1] - a[..., 1]) * (c[..., 0] - a[..., 0]))


@dataclass(eq=False)
class Alaprajz:
    """Egy szint alaprajza: méretek, szobák és a belőlük számolt falak.

    A falak a létrehozáskor készülnek el; ha a szobák változnak, új
    Alaprajz-objektumot kell létrehozni.
    """

    nev: str
    szelesseg_m: float
    magassag_m: float
    szobak: list[Szoba] = field(default_factory=list)
    hatterkep: str | None = None  # opcionális kép (pl. lefotózott menekülési terv)
    falak: list[Fal] = field(init=False, repr=False)

    def __post_init__(self):
        self._ellenoriz()
        self.falak = falak_szobakbol(self.szobak) if self.szobak else []
        # A falak (W, 4) alakú tömbben: x1, y1, x2, y2 – ezzel számol a falak_szama.
        self._fal_tomb = np.array([[f.x1, f.y1, f.x2, f.y2] for f in self.falak],
                                  dtype=float).reshape(-1, 4)

    def _ellenoriz(self):
        """Ésszerűségi ellenőrzés: pozitív méretek, a szobák az alaprajzon belül."""
        if self.szelesseg_m <= 0 or self.magassag_m <= 0:
            raise AlaprajzHiba("Az alaprajz szélessége és magassága legyen pozitív.")
        for s in self.szobak:
            if s.szelesseg <= 0 or s.magassag <= 0:
                raise AlaprajzHiba(f"A(z) „{s.nev}” szoba mérete nem pozitív.")
            if (s.x < -TURES or s.y < -TURES
                    or s.x + s.szelesseg > self.szelesseg_m + TURES
                    or s.y + s.magassag > self.magassag_m + TURES):
                raise AlaprajzHiba(f"A(z) „{s.nev}” szoba kilóg az alaprajzról.")

    def szoba_neve(self, x: float, y: float) -> str | None:
        """Annak a szobának a neve, amelyben a pont van (ha egyikben sincs: None)."""
        for s in self.szobak:
            if s.tartalmazza(x, y):
                return s.nev
        return None

    def falak_szama(self, kezdo, cel) -> np.ndarray:
        """Hány falat metsz a kezdőpontból a célpontba húzott szakasz.

        `kezdo` és `cel` (..., 2) alakú tömbök (x, y párok), és a numpy
        szabályai szerint kiterjeszthetők: például (N, 1, 2) és (1, M, 2)
        bemenetre (N, M) alakú eredmény jön, vagyis minden párra egy szám.

        Két szakasz akkor metszi egymást, ha mindkettő végpontjai a másik
        egyenesének két különböző oldalán vannak (a vektoriális szorzatok
        előjele ellentétes). Az érintés nem számít metszésnek.
        """
        p = np.asarray(kezdo, dtype=float)[..., np.newaxis, :]  # (..., 1, 2)
        q = np.asarray(cel, dtype=float)[..., np.newaxis, :]
        a = self._fal_tomb[:, 0:2]  # falak kezdőpontjai, (W, 2)
        b = self._fal_tomb[:, 2:4]  # falak végpontjai,   (W, 2)

        fal_ket_oldalan = _irany(a, b, p) * _irany(a, b, q) < 0
        szakasz_ket_oldalan = _irany(p, q, a) * _irany(p, q, b) < 0
        return np.sum(fal_ket_oldalan & szakasz_ket_oldalan, axis=-1)

    def szotar(self) -> dict:
        """JSON-ba írható szótár (a falakat nem mentjük, mert a szobákból számolhatók)."""
        return {
            "nev": self.nev,
            "szelesseg_m": self.szelesseg_m,
            "magassag_m": self.magassag_m,
            "hatterkep": self.hatterkep,
            "szobak": [asdict(s) for s in self.szobak],
        }

    @classmethod
    def szotarbol(cls, adat: dict) -> "Alaprajz":
        """Alaprajz létrehozása a szotar() által előállított (vagy kézzel írt) szótárból."""
        try:
            szobak = [Szoba(nev=str(s["nev"]), x=float(s["x"]), y=float(s["y"]),
                            szelesseg=float(s["szelesseg"]), magassag=float(s["magassag"]))
                      for s in adat.get("szobak", [])]
            return cls(nev=str(adat.get("nev", "Névtelen alaprajz")),
                       szelesseg_m=float(adat["szelesseg_m"]),
                       magassag_m=float(adat["magassag_m"]),
                       szobak=szobak,
                       hatterkep=adat.get("hatterkep"))
        except KeyError as hiba:
            raise AlaprajzHiba(f"Hiányzó mező az alaprajzban: {hiba}") from hiba
        except (TypeError, ValueError, AttributeError) as hiba:
            raise AlaprajzHiba(f"Hibás érték az alaprajzban: {hiba}") from hiba


def alaprajz_betoltese(utvonal: str | Path) -> Alaprajz:
    """Alaprajz beolvasása JSON-fájlból (pl. az adatok/ mappa mintáiból)."""
    try:
        adat = json.loads(Path(utvonal).read_text(encoding="utf-8"))
    except OSError as hiba:
        raise AlaprajzHiba(f"Az alaprajzfájl nem olvasható: {hiba}") from hiba
    except json.JSONDecodeError as hiba:
        raise AlaprajzHiba(f"Az alaprajzfájl nem érvényes JSON: {hiba}") from hiba
    return Alaprajz.szotarbol(adat)
