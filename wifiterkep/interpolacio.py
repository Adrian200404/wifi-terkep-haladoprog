"""Hőtérkép a mérési pontokból: interpoláció egy szabályos rácsra, és gyenge zónák.

Miért kell? Csak néhány tucat pontban mérünk, a hőtérképhez viszont az egész
alaprajzon kell érték. Az interpoláció a mért pontok közötti helyekre becsül.

Módszerek:
- IDW (inverse distance weighting, saját numpy-megvalósítás): a közelebbi mért
  pont többet számít. Egyszerű, mindig működik, és a mért pontokban pontosan a
  mért értéket adja vissza.
- Lineáris (scipy griddata): a pontokat háromszögekre bontja (Delaunay), és
  minden háromszögön belül síklappal becsül.
- Modell és hibrid: a terjedési modell (modell.py) becslése, illetve a modell
  plusz a modell hibáinak IDW-je. A modellt függvényként kapjuk, így ez a modul
  nem függ a modell.py-tól.

dBm-ben interpolálunk, mert a jel a távolsággal logaritmikusan gyengül, így a
dBm-skálán a változás közel egyenletes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from scipy import ndimage
from scipy.interpolate import griddata
from scipy.spatial import QhullError

from .adatok import MeresiPont
from .alaprajz import Alaprajz
from .statisztika import KUSZOB_ALAP_DBM

MODSZEREK = {"idw": "IDW", "linearis": "Lineáris", "modell": "Fizikai modell", "hibrid": "Hibrid"}


@dataclass
class Racs:
    """Szabályos rács az alaprajzon; az értékek a cellák középpontjaira vonatkoznak."""
    x: np.ndarray       # az oszlopok középpontjai (nx,)
    y: np.ndarray       # a sorok középpontjai (ny,)
    lepes: float        # cellaméret méterben

    @property
    def alak(self) -> tuple[int, int]:
        return len(self.y), len(self.x)

    def pontok(self) -> np.ndarray:
        """Az összes cellaközéppont (ny·nx, 2) alakú tömbben, soronként."""
        xx, yy = np.meshgrid(self.x, self.y)
        return np.column_stack([xx.ravel(), yy.ravel()])

    def kiterjedes(self) -> tuple[float, float, float, float]:
        """(bal, jobb, alsó, felső) a matplotlib imshow extent paraméteréhez (y lefelé nő)."""
        f = self.lepes / 2
        return self.x[0] - f, self.x[-1] + f, self.y[-1] + f, self.y[0] - f


def racs_keszitese(szelesseg: float, magassag: float, felbontas: int = 120,
                   lepes: float | None = None) -> Racs:
    """Rács a hosszabbik oldal mentén `felbontas` cellával (vagy adott lépésközzel)."""
    lepes = lepes or max(szelesseg, magassag) / felbontas
    return Racs(np.arange(lepes / 2, szelesseg, lepes), np.arange(lepes / 2, magassag, lepes), lepes)


def epuleten_belul(alaprajz: Alaprajz, xy) -> np.ndarray:
    """Logikai maszk: melyik pont esik valamelyik szobába. Szobák nélkül minden pont belül van."""
    xy = np.asarray(xy, dtype=float)
    if not alaprajz.szobak:
        return np.ones(xy.shape[:-1], dtype=bool)
    maszk = np.zeros(xy.shape[:-1], dtype=bool)
    for s in alaprajz.szobak:
        maszk |= _szobaban(s, xy)
    return maszk


def _szobaban(szoba, xy: np.ndarray) -> np.ndarray:
    """Logikai maszk: melyik pont esik a szoba téglalapjába (a széleket is beleértve)."""
    x, y = xy[..., 0], xy[..., 1]
    return ((x >= szoba.x) & (x <= szoba.x + szoba.szelesseg)
            & (y >= szoba.y) & (y <= szoba.y + szoba.magassag))


def tombok(pontok: list[MeresiPont]) -> tuple[np.ndarray, np.ndarray]:
    """Mérési pontok → (koordináták (N, 2), dBm értékek (N,)) numpy tömbök."""
    return (np.array([(p.x, p.y) for p in pontok], dtype=float).reshape(-1, 2),
            np.array([p.dbm for p in pontok], dtype=float))


def idw(pontok, ertekek, cel, hatvany: float = 2.0) -> np.ndarray:
    """Inverz távolsággal súlyozott átlag:  z(c) = Σ wᵢ·zᵢ / Σ wᵢ,  ahol wᵢ = 1 / dᵢᵖ.

    A p = 2 hatvány a szokásos választás: kétszer olyan messze lévő pont negyed
    akkora súlyt kap. Az összes célpont-mérési pont távolságot egyszerre, egy
    (M, N) mátrixban számoljuk (numpy broadcasting), ciklus nélkül.
    """
    pontok = np.asarray(pontok, dtype=float).reshape(-1, 2)
    ertekek = np.asarray(ertekek, dtype=float)
    cel = np.asarray(cel, dtype=float).reshape(-1, 2)
    if len(pontok) == 0:
        raise ValueError("Az interpolációhoz legalább egy mérési pont kell.")

    tav = np.linalg.norm(cel[:, np.newaxis, :] - pontok[np.newaxis, :, :], axis=-1)  # (M, N)
    egyezik = tav < 1e-9
    suly = 1.0 / np.where(egyezik, 1.0, tav) ** hatvany      # a nullával osztás elkerülése
    eredmeny = suly @ ertekek / suly.sum(axis=1)
    # Ha a célpont épp egy mérési pontra esik, a mért értéket adjuk vissza.
    talalt = egyezik.any(axis=1)
    eredmeny[talalt] = ertekek[egyezik[talalt].argmax(axis=1)]
    return eredmeny


def linearis(pontok, ertekek, cel) -> np.ndarray:
    """Lineáris interpoláció háromszögeken (scipy griddata).

    A mért pontok konvex burkán kívül nincs háromszög, ott a legközelebbi mért
    értéket használjuk. Ha a háromszögelés nem lehetséges (3-nál kevesebb pont,
    vagy mind egy egyenesen), IDW-re váltunk.
    """
    pontok = np.asarray(pontok, dtype=float).reshape(-1, 2)
    cel = np.asarray(cel, dtype=float).reshape(-1, 2)
    try:
        z = griddata(pontok, ertekek, cel, method="linear")
    except (QhullError, ValueError):
        return idw(pontok, ertekek, cel)
    kint = np.isnan(z)
    if kint.any():
        z[kint] = griddata(pontok, ertekek, cel[kint], method="nearest")
    return z


def hibrid(pontok, ertekek, cel, modell_becsles: Callable[[np.ndarray], np.ndarray],
           hatvany: float = 2.0) -> np.ndarray:
    """Modell + a modell hibáinak (maradékainak) IDW-je.

    A modell adja a fizikát (a falak „árnyékát” is), az IDW pedig a helyi
    eltéréseket javítja: a mérési pontokban pontosan a mért értéket kapjuk.
    """
    pontok = np.asarray(pontok, dtype=float).reshape(-1, 2)
    maradek = np.asarray(ertekek, dtype=float) - modell_becsles(pontok)
    return modell_becsles(cel) + idw(pontok, maradek, cel, hatvany)


def hoterkep(pontok, ertekek, racs: Racs, modszer: str = "idw",
             modell_becsles: Callable[[np.ndarray], np.ndarray] | None = None,
             alaprajz: Alaprajz | None = None) -> np.ndarray:
    """A rács minden cellájára becsült dBm, (ny, nx) alakban.

    Ha az alaprajzot is megadjuk, az épületen kívüli cellák NaN-t kapnak (a
    matplotlib ezeket átlátszónak rajzolja, és a gyenge zónákba sem számítanak).
    """
    cel = racs.pontok()
    if modszer == "idw":
        z = idw(pontok, ertekek, cel)
    elif modszer == "linearis":
        z = linearis(pontok, ertekek, cel)
    elif modszer in ("modell", "hibrid"):
        if modell_becsles is None:
            raise ValueError("A modell alapú hőtérképhez illesztett terjedési modell kell.")
        z = modell_becsles(cel) if modszer == "modell" else hibrid(pontok, ertekek, cel, modell_becsles)
    else:
        raise ValueError(f"Ismeretlen módszer: {modszer} (lehetséges: {', '.join(MODSZEREK)})")
    if alaprajz is not None:
        z = np.where(epuleten_belul(alaprajz, cel), z, np.nan)
    return z.reshape(racs.alak)


@dataclass
class GyengeZona:
    """A küszöb alatti jelű terület egy összefüggő darabja."""
    terulet_m2: float
    kozeppont: tuple[float, float]
    legrosszabb_dbm: float
    szoba: str | None = None                                       # a középpont szobája
    erintett_szobak: list[str] = field(default_factory=list)       # a legnagyobb érintett résztől


def gyenge_zonak(terkep: np.ndarray, racs: Racs, kuszob_dbm: float = KUSZOB_ALAP_DBM,
                 alaprajz: Alaprajz | None = None, min_terulet_m2: float = 0.5) -> list[GyengeZona]:
    """A küszöb alatti összefüggő területek, a legnagyobbtól kezdve.

    A scipy.ndimage.label összefüggő komponenseket címkéz (mint a festőprogramok
    kitöltő vödre): az élben szomszédos küszöb alatti cellák egy zónába kerülnek.
    A nagyon kicsi zónákat elhagyjuk, mert azok inkább interpolációs zajok.
    """
    maszk = terkep < kuszob_dbm                 # a NaN cellák (épületen kívül) hamisak
    cimkek, darab = ndimage.label(maszk)
    if darab == 0:
        return []
    indexek = np.arange(1, darab + 1)
    cellak = ndimage.sum_labels(maszk, cimkek, indexek)
    kozeppontok = ndimage.center_of_mass(maszk, cimkek, indexek)   # (sor, oszlop) párok
    minimumok = ndimage.minimum(terkep, cimkek, indexek)

    # Melyik cella melyik szobában van (-1: egyikben sem); ebből számoljuk az érintett szobákat.
    szoba_index = np.full(racs.alak[0] * racs.alak[1], -1)
    szobak = alaprajz.szobak if alaprajz else []
    racspontok = racs.pontok()
    for i, s in enumerate(szobak):
        szoba_index[_szobaban(s, racspontok)] = i
    szoba_index = szoba_index.reshape(racs.alak)

    zonak = []
    for cimke, cellaszam, (sor, oszlop), legrosszabb in zip(indexek, cellak, kozeppontok, minimumok):
        terulet = float(cellaszam) * racs.lepes ** 2
        if terulet < min_terulet_m2:
            continue
        x, y = racs.x[0] + oszlop * racs.lepes, racs.y[0] + sor * racs.lepes
        erintett = szoba_index[(cimkek == cimke) & (szoba_index >= 0)]
        darabok = np.bincount(erintett, minlength=len(szobak))
        zonak.append(GyengeZona(
            terulet_m2=round(terulet, 1), kozeppont=(round(float(x), 2), round(float(y), 2)),
            legrosszabb_dbm=round(float(legrosszabb), 1),
            szoba=alaprajz.szoba_neve(x, y) if alaprajz else None,
            erintett_szobak=[szobak[i].nev for i in np.argsort(-darabok) if darabok[i] > 0],
        ))
    return sorted(zonak, key=lambda z: -z.terulet_m2)
