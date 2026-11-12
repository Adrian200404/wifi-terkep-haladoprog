"""Rádióterjedési modell, routerhely-becslés és router-elhelyezés tervezése.

A modell (log-distance path loss, falcsillapítással):

    RSSI(d, k) = A − 10·n·log10(d) − L·k

    A – a jelszint 1 m-re a routertől (dBm)
    n – útcsillapítási kitevő: szabad térben 2, épületben jellemzően 2–4
    L – egy fal csillapítása (dB), k – a router és a pont közötti falak száma
    d – a távolság méterben

A modell az A, n, L paraméterekben lineáris, ezért a mérésekre a legkisebb
négyzetek módszerével illeszthető. Ebből három dolog következik:
1. ismert routerhelynél megkapjuk az épületre jellemző n-t és L-t;
2. ismeretlen routerhelynél rácskereséssel megbecsüljük a helyét;
3. az illesztett modellel bármely routerhelyre előre jelezhető a lefedettség,
   így megkereshető a legjobb hely.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import lsq_linear

from .alaprajz import Alaprajz
from .interpolacio import epuleten_belul, racs_keszitese
from .statisztika import KUSZOB_ALAP_DBM


class ModellHiba(Exception):
    """A modell nem illeszthető (például túl kevés a mérési pont)."""


MIN_TAVOLSAG_M = 0.5        # a log10(0) elkerülésére; a router közvetlen közelében a modell úgysem érvényes
MIN_FALTAV_M = 0.3          # a javasolt routerhely legalább ennyire legyen a falaktól
ALAP_FAL_DB = 5.0           # ha egyik mérés sem lát falon át, L nem becsülhető: tipikus belső falérték
# A paraméterek fizikailag értelmes tartománya: (A, n, L)
ALSO_KORLAT = np.array([-90.0, 1.5, 0.0])
FELSO_KORLAT = np.array([0.0, 6.0, 20.0])
_MAX_TOMBELEM = 2_000_000   # ennyi elemnél nagyobb köztes tömböt nem hozunk létre egyszerre


@dataclass
class TerjedesiModell:
    """Egy illesztett modell: a router helye és a három paraméter."""
    router: tuple[float, float]
    a_dbm: float
    n: float
    l_db: float
    rmse_db: float = 0.0          # illesztési hiba: az eltérések négyzetes átlagának gyöke
    alaprajz: Alaprajz | None = field(default=None, repr=False)

    def becsles(self, xy) -> np.ndarray:
        """A modell szerinti jel (dBm) a megadott (M, 2) pontokban."""
        xy = np.asarray(xy, dtype=float).reshape(-1, 2)
        logd, falak = _jellemzok(np.array([self.router]), xy, self.alaprajz)
        return (self.a_dbm - 10 * self.n * logd - self.l_db * falak)[0]

    def jel(self, x: float, y: float) -> float:
        """Egyetlen pont jele; a SzimulaltMero jel_fuggveny-eként használható."""
        return float(self.becsles([(x, y)])[0])


def falak_szama_darabolva(alaprajz: Alaprajz | None, kezdo, cel) -> np.ndarray:
    """Falszám minden (kezdő, cél) párra, (K, M) alakban.

    Az Alaprajz.falak_szama() egy (K, M, falak száma) méretű köztes tömbbel
    dolgozik, ami sok jelöltnél több száz MB lenne, ezért soronként darabokban hívjuk.
    """
    kezdo = np.asarray(kezdo, dtype=float).reshape(-1, 2)
    cel = np.asarray(cel, dtype=float).reshape(-1, 2)
    eredmeny = np.zeros((len(kezdo), len(cel)), dtype=float)
    if alaprajz is None or not alaprajz.falak:
        return eredmeny
    darab = max(1, _MAX_TOMBELEM // max(1, len(cel) * len(alaprajz.falak)))
    for i in range(0, len(kezdo), darab):
        eredmeny[i:i + darab] = alaprajz.falak_szama(kezdo[i:i + darab, np.newaxis, :],
                                                     cel[np.newaxis, :, :])
    return eredmeny


def _jellemzok(routerek, pontok, alaprajz):
    """log10(d) és a falak száma minden (router, pont) párra: két (K, N) tömb."""
    tav = np.linalg.norm(routerek[:, np.newaxis, :] - pontok[np.newaxis, :, :], axis=-1)
    return np.log10(np.maximum(tav, MIN_TAVOLSAG_M)), falak_szama_darabolva(alaprajz, routerek, pontok)


def _bemenet(pontok, ertekek) -> tuple[np.ndarray, np.ndarray]:
    pontok = np.asarray(pontok, dtype=float).reshape(-1, 2)
    ertekek = np.asarray(ertekek, dtype=float)
    if len(pontok) != len(ertekek):
        raise ValueError("A pontok és az értékek száma eltér.")
    if len(pontok) < 3:
        raise ModellHiba("A modell illesztéséhez legalább 3 mérési pont kell.")
    return pontok, ertekek


def illesztes(pontok, ertekek, router: tuple[float, float],
              alaprajz: Alaprajz | None = None) -> TerjedesiModell:
    """A, n, L illesztése ismert routerhelynél, korlátos legkisebb négyzetekkel.

    A mérésekből egy X·β ≈ y egyenletrendszer lesz, ahol X sorai [1, −10·log10(d), −k],
    β = (A, n, L), y a mért dBm. A scipy lsq_linear a ‖X·β − y‖² minimumát keresi
    úgy, hogy β a fizikailag értelmes tartományban maradjon. Korlát nélkül kevés
    vagy rosszul elhelyezett pontnál értelmetlen eredmény jöhetne ki (pl. negatív L).
    """
    pontok, ertekek = _bemenet(pontok, ertekek)
    logd, falak = (t[0] for t in _jellemzok(np.array([router], dtype=float), pontok, alaprajz))
    X = np.column_stack([np.ones(len(pontok)), -10 * logd, -falak])

    if falak.any():
        beta = lsq_linear(X, ertekek, bounds=(ALSO_KORLAT, FELSO_KORLAT)).x
    else:
        # Egyik mérés sem lát falon át, így L-re nincs információ: rögzítjük, a többit illesztjük.
        beta = np.append(lsq_linear(X[:, :2], ertekek, bounds=(ALSO_KORLAT[:2], FELSO_KORLAT[:2])).x,
                         ALAP_FAL_DB)
    rmse = float(np.sqrt(np.mean((X @ beta - ertekek) ** 2)))
    return TerjedesiModell(router=(float(router[0]), float(router[1])), a_dbm=float(beta[0]),
                           n=float(beta[1]), l_db=float(beta[2]), rmse_db=rmse, alaprajz=alaprajz)


def _jeloltek_hibaja(jeloltek, pontok, ertekek, alaprajz) -> np.ndarray:
    """Minden jelölt routerhelyre az illesztés négyzetes hibaösszege, egyszerre.

    Minden jelölthöz saját X mátrix tartozik; a normálegyenleteket (XᵀX)·β = Xᵀy
    az összes jelöltre egy kötegben oldjuk meg (np.linalg.solve (K, 3, 3)-as
    tömbön). A kis 1e-6·I tag akkor is megoldhatóvá teszi, ha az X egyik
    oszlopa csupa nulla (pl. nincs fal). A megoldást a korlátok közé szorítjuk:
    ez a kereséshez elég jó; a nyertes helyen a végső illesztés már pontos.
    """
    logd, falak = _jellemzok(jeloltek, pontok, alaprajz)
    X = np.stack([np.ones_like(logd), -10 * logd, -falak], axis=-1)          # (K, N, 3)
    Xt = X.transpose(0, 2, 1)
    beta = np.linalg.solve(Xt @ X + 1e-6 * np.eye(3), (Xt @ ertekek)[..., np.newaxis])[..., 0]
    beta = np.clip(beta, ALSO_KORLAT, FELSO_KORLAT)
    maradek = (X @ beta[..., np.newaxis])[..., 0] - ertekek
    return np.sum(maradek ** 2, axis=1)


def _racspontok(alaprajz: Alaprajz, lepes: float) -> np.ndarray:
    """Az épületen belüli rácspontok adott lépésközzel."""
    pontok = racs_keszitese(alaprajz.szelesseg_m, alaprajz.magassag_m, lepes=lepes).pontok()
    return pontok[epuleten_belul(alaprajz, pontok)]


def _faltol_tavol(alaprajz: Alaprajz, pontok: np.ndarray, tav_m: float = MIN_FALTAV_M) -> np.ndarray:
    """Maszk: a falaktól legalább tav_m-re lévő pontok.

    Erre azért van szükség, mert a falszámlálásban az érintés nem metszés: egy
    pontosan falon álló jelölt jele „nem megy át” azon a falon, így a keresés
    ezt a kiskaput választaná. A pont–szakasz távolságot vetítéssel számoljuk:
    t a vetület helye a falon (0–1 közé szorítva), a távolság a vetülettől mérendő.
    """
    maszk = np.ones(len(pontok), dtype=bool)
    for f in alaprajz.falak:
        a = np.array([f.x1, f.y1])
        irany = np.array([f.x2 - f.x1, f.y2 - f.y1])
        t = np.clip((pontok - a) @ irany / max(float(irany @ irany), 1e-12), 0.0, 1.0)
        maszk &= np.linalg.norm(pontok - (a + t[:, np.newaxis] * irany), axis=1) >= tav_m
    return maszk


def _falaktol_tavoli_jeloltek(alaprajz: Alaprajz, jeloltek: np.ndarray) -> np.ndarray:
    """A becsléshez is csak falaktól távoli jelöltet veszünk (a kiskapu ugyanaz, mint az
    elhelyezésnél). Ha egy sincs (nagyon szűk alaprajz), az összeset megtartjuk."""
    maszk = _faltol_tavol(alaprajz, jeloltek)
    return jeloltek[maszk] if maszk.any() else jeloltek


def router_becslese(pontok, ertekek, alaprajz: Alaprajz, lepes_m: float = 1.0) -> TerjedesiModell:
    """Ismeretlen routerhely becslése durva–finom rácskereséssel.

    Minden jelölt helyre illesztjük a modellt; az a hely nyer, ahol a mérések a
    legjobban illeszkednek (legkisebb hibaösszeg). Először 1 m-es rácson keresünk
    az egész épületben, aztán a legjobb hely körül ötször sűrűbb rácson.
    """
    pontok, ertekek = _bemenet(pontok, ertekek)
    durva = _falaktol_tavoli_jeloltek(alaprajz, _racspontok(alaprajz, lepes_m))
    legjobb = durva[np.argmin(_jeloltek_hibaja(durva, pontok, ertekek, alaprajz))]

    eltolas = np.linspace(-lepes_m, lepes_m, 11)
    dx, dy = np.meshgrid(eltolas, eltolas)
    finom = legjobb + np.column_stack([dx.ravel(), dy.ravel()])
    finom = _falaktol_tavoli_jeloltek(alaprajz, finom[epuleten_belul(alaprajz, finom)])
    legjobb = finom[np.argmin(_jeloltek_hibaja(finom, pontok, ertekek, alaprajz))]
    return illesztes(pontok, ertekek, (legjobb[0], legjobb[1]), alaprajz)


@dataclass
class ElhelyezesiTerv:
    """Az elhelyezés-tervezés eredménye."""
    routerek: list[tuple[float, float]]
    lefedettseg: list[float]     # a küszöb feletti terület aránya 1, 2, … router után (0–1)
    atlag_dbm: float
    leggyengebb_dbm: float


def elhelyezes(alaprajz: Alaprajz, modell: TerjedesiModell, router_db: int = 1,
               kuszob_dbm: float = KUSZOB_ALAP_DBM, jelolt_lepes_m: float = 1.0,
               ertekelo_lepes_m: float = 0.5) -> ElhelyezesiTerv:
    """Hova kerüljön a router (vagy több router), hogy a lehető legnagyobb terület legyen küszöb felett?

    1. Jelölt helyek 1 m-es rácson, értékelő pontok 0,5 m-es rácson, az épületen belül.
    2. Az illesztett modellel (A, n, L) kiszámoljuk a jelet minden jelöltre
       minden értékelő pontban: egy S (jelöltek × pontok) mátrix.
    3. Mohó algoritmus: minden lépésben azt a jelöltet vesszük hozzá, amelyikkel
       a legtöbb pont kerül a küszöb fölé (egy pontban a legerősebb router jele
       számít). Egyenlőségnél a nagyobb átlagjel dönt.
    4. Cserés javítás minden lépés után (_finomitas).

    Egy routernél ez az összes jelölt kipróbálása, vagyis a rácson a legjobb
    megoldás. Több routernél a mohó módszer önmagában is eléri az optimum
    legalább (1 − 1/e) ≈ 63%-át (ez a lefedési feladatra bizonyított), a cserék
    ezen csak javíthatnak. A kimerítő keresésnél nagyságrendekkel gyorsabb.

    A `lefedettseg` k. eleme a k routerrel talált legjobb terv lefedettsége; a
    `routerek` a végső terv, mert a cserék a korábban választott helyeket is módosítják.
    """
    if router_db < 1:
        raise ValueError("Legalább egy routert kell elhelyezni.")
    jeloltek = _racspontok(alaprajz, jelolt_lepes_m)
    jeloltek = jeloltek[_faltol_tavol(alaprajz, jeloltek)]
    if len(jeloltek) == 0:
        raise ModellHiba("Az alaprajzon nincs a falaktól elég távoli hely a router számára.")
    ertekelo = _racspontok(alaprajz, ertekelo_lepes_m)
    logd, falak = _jellemzok(jeloltek, ertekelo, alaprajz)
    jel = modell.a_dbm - 10 * modell.n * logd - modell.l_db * falak          # (K, M)

    valasztott: list[int] = []
    lefedettsegek = []
    for _ in range(router_db):
        valasztott.append(_legjobb_jelolt(jel, _legerosebb_jel(jel, valasztott), kuszob_dbm))
        _finomitas(jel, valasztott, kuszob_dbm)
        lefedettsegek.append(_pontszam(_legerosebb_jel(jel, valasztott), kuszob_dbm)[0])

    legjobb_jel = _legerosebb_jel(jel, valasztott)
    return ElhelyezesiTerv(routerek=[(float(jeloltek[i, 0]), float(jeloltek[i, 1])) for i in valasztott],
                           lefedettseg=lefedettsegek, atlag_dbm=float(np.mean(legjobb_jel)),
                           leggyengebb_dbm=float(np.min(legjobb_jel)))


def _legerosebb_jel(jel: np.ndarray, routerek: list[int]) -> np.ndarray:
    """Pontonként a megadott routerek közül a legerősebb jele (router nélkül −végtelen)."""
    if not routerek:
        return np.full(jel.shape[1], -np.inf)
    return jel[routerek].max(axis=0)


def _pontszam(pontok_jele: np.ndarray, kuszob_dbm: float) -> tuple[float, float]:
    """(lefedettség, átlagjel): tuple-ként hasonlítva elsődlegesen a lefedettség dönt."""
    return float(np.mean(pontok_jele >= kuszob_dbm)), float(np.mean(pontok_jele))


def _legjobb_jelolt(jel: np.ndarray, meglevo: np.ndarray, kuszob_dbm: float) -> int:
    """Az a jelölt, amelyik a meglévő routerek mellé téve a legjobb eredményt adja."""
    uj = np.maximum(jel, meglevo)
    return int(np.lexsort((np.mean(uj, axis=1), np.mean(uj >= kuszob_dbm, axis=1)))[-1])


def _finomitas(jel: np.ndarray, valasztott: list[int], kuszob_dbm: float, max_kor: int = 20) -> None:
    """Cserés javítás: minden routert újra elhelyezünk a többihez képest, amíg van javulás.

    Erre azért van szükség, mert a mohó módszer első routere mindig középre
    kerül, mert egyedül ott a legjobb, pedig kettő esetén rossz helyen van: egy
    hosszú folyosón így a két vég egyike lefedetlen maradna. Csak valódi javulásnál
    cserélünk, ezért az eredmény soha nem lesz rosszabb a mohó megoldásnál.
    """
    for _ in range(max_kor):
        javult = False
        for j in range(len(valasztott)):
            tobbi = _legerosebb_jel(jel, valasztott[:j] + valasztott[j + 1:])
            i = _legjobb_jelolt(jel, tobbi, kuszob_dbm)
            if (_pontszam(np.maximum(jel[i], tobbi), kuszob_dbm)
                    > _pontszam(np.maximum(jel[valasztott[j]], tobbi), kuszob_dbm)):
                valasztott[j] = i
                javult = True
        if not javult:
            return
