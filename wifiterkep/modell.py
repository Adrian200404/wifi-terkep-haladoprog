"""Rádióterjedési modell: Motley–Keenan-féle többfalas modell.

    jel(d, k) = A − 10 · n · log10(d) − L · k

    A – a jelszint 1 méterre a routertől (dBm)
    n – milyen gyorsan gyengül a jel a távolsággal (szabad térben 2, épületben 2–4)
    L – egy fal csillapítása (dB)
    d – a távolság a routertől (m), k – a közbeeső falak száma

A modell az A, n, L számokban lineáris, ezért a mérésekből a legkisebb
négyzetek módszerével kiszámolhatók („betaníthatók”).
"""
import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import lsq_linear

MIN_TAVOLSAG = 0.5          # a log10(0) elkerülésére; a router mellett a modell úgysem pontos
ALSO_KORLAT = [-90, 1.5, 0]  # A, n, L legkisebb megengedett értéke
FELSO_KORLAT = [0, 6, 20]    # A, n, L legnagyobb megengedett értéke
ALAP_FALCSILLAPITAS = 5.0    # ha egyik mérés sem lát falon át, L nem számolható ki


@dataclass
class Modell:
    """Egy betanított modell: a router helye és a három szám."""
    router: tuple       # (x, y)
    a: float
    n: float
    l: float
    hiba: float         # átlagos eltérés a mérésektől (dB), RMSE
    alaprajz: object

    def jel(self, x, y):
        """A modell szerinti jel (dBm). Az x, y lehet szám vagy numpy tömb is."""
        rx, ry = self.router
        d = np.maximum(np.hypot(np.asarray(x) - rx, np.asarray(y) - ry), MIN_TAVOLSAG)
        k = self.alaprajz.falak_szama(rx, ry, x, y)
        return self.a - 10 * self.n * np.log10(d) - self.l * k


def illesztes(alaprajz, pontok, router):
    """Az A, n, L kiszámolása a mérésekből, ismert routerhelynél.

    Minden mérés egy egyenlet:   mért jel = A·1 + n·(−10·log10 d) + L·(−k)
    Ezt mátrixosan írjuk:        y ≈ X · [A, n, L]
    A scipy lsq_linear megkeresi azt az [A, n, L]-t, amelynél a hibák
    négyzetösszege a legkisebb, úgy, hogy az értékek a korlátokon belül
    maradjanak (korlátos legkisebb négyzetek módszere).
    """
    if len(pontok) < 3:
        raise ValueError("A modellhez legalább 3 mérés kell.")
    x = np.array([p.x for p in pontok])
    y = np.array([p.y for p in pontok])
    mert = np.array([p.dbm for p in pontok])

    d = np.maximum(np.hypot(x - router[0], y - router[1]), MIN_TAVOLSAG)
    k = alaprajz.falak_szama(router[0], router[1], x, y)
    X = np.column_stack([np.ones(len(mert)), -10 * np.log10(d), -k])

    if k.max() > 0:
        a, n, l = lsq_linear(X, mert, bounds=(ALSO_KORLAT, FELSO_KORLAT)).x
    else:
        # Egyik mérés sem lát falon át: L-t egy szokásos értékre állítjuk, csak A-t és n-t számoljuk.
        a, n = lsq_linear(X[:, :2], mert, bounds=(ALSO_KORLAT[:2], FELSO_KORLAT[:2])).x
        l = ALAP_FALCSILLAPITAS

    becsult = X @ np.array([a, n, l])
    hiba = math.sqrt(np.mean((becsult - mert) ** 2))
    return Modell(tuple(router), float(a), float(n), float(l), hiba, alaprajz)


def jelolt_helyek(alaprajz, lepes=1.0):
    """Lehetséges routerhelyek rácson: szobán belül, és nem túl közel a falakhoz."""
    helyek = []
    x = lepes / 2
    while x < alaprajz.szelesseg_m:
        y = lepes / 2
        while y < alaprajz.magassag_m:
            if alaprajz.szoba_neve(x, y) and not alaprajz.falhoz_kozel(x, y):
                helyek.append((x, y))
            y += lepes
        x += lepes
    return helyek


def router_becslese(alaprajz, pontok, lepes=1.0):
    """Ha nem tudjuk, hol a router: rácskeresés.

    Minden lehetséges helyre betanítjuk a modellt, és az a hely nyer,
    ahol a modell a legjobban illeszkedik a mérésekhez (legkisebb hiba).
    """
    if len(pontok) < 6:
        raise ValueError("A routerhely becsléséhez legalább 6 mérés kell.")
    legjobb = None
    for hely in jelolt_helyek(alaprajz, lepes):
        modell = illesztes(alaprajz, pontok, hely)
        if legjobb is None or modell.hiba < legjobb.hiba:
            legjobb = modell
    return legjobb


def routerjavaslat(modell, kuszob_dbm, lepes=1.0):
    """Hova tegyük a routert, hogy a lehető legnagyobb terület legyen a küszöb felett?

    Minden lehetséges helyre kiszámoljuk a modellel (ugyanazzal az A, n, L-lel)
    a jelet az épület pontjaiban, és az a hely nyer, ahol a legtöbb pont
    éri el a küszöböt. Egyenlőségnél a nagyobb átlagjel dönt.
    """
    alaprajz = modell.alaprajz
    # Az értékelő pontok: fél méterenként, az épületen belül.
    pontok = [(x, y) for x, y in racspontok(alaprajz, 0.5)]
    px = np.array([p[0] for p in pontok])
    py = np.array([p[1] for p in pontok])

    legjobb = None
    for hely in jelolt_helyek(alaprajz, lepes):
        proba = Modell(hely, modell.a, modell.n, modell.l, 0.0, alaprajz)
        jelek = proba.jel(px, py)
        lefedettseg = float(np.mean(jelek >= kuszob_dbm))
        pontszam = (lefedettseg, float(np.mean(jelek)))
        if legjobb is None or pontszam > legjobb[0]:
            legjobb = (pontszam, hely)
    return {"hely": legjobb[1], "lefedettseg": legjobb[0][0]}


def racspontok(alaprajz, lepes):
    """Az épületen belüli rácspontok listája, lepes méterenként."""
    pontok = []
    x = lepes / 2
    while x < alaprajz.szelesseg_m:
        y = lepes / 2
        while y < alaprajz.magassag_m:
            if alaprajz.szoba_neve(x, y):
                pontok.append((x, y))
            y += lepes
        x += lepes
    return pontok
