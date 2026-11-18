"""Bemutató projektek szimulált mérésekkel, valódi wifi nélkül.

A minta alaprajzokhoz megadunk egy „igazi” routert és modellt, és ebből
szimulált méréseket készítünk. Mivel tudjuk a helyes választ, látszik,
hogy a program visszakapja-e.
"""
import random
from pathlib import Path

from .adatok import Halozat, Projekt
from .alaprajz import alaprajz_betoltese
from .meres import SzimulaltMero
from .modell import Modell

ADAT_MAPPA = Path(__file__).resolve().parent.parent / "adatok"

# név: (fájl, router helye, A, n, L, a mérési pontok távolsága méterben)
DEMOK = {
    "lakas": ("minta_lakas.json", (1.0, 1.0), -38.0, 2.8, 6.0, 1.5),
    "oktatasi": ("minta_oktatasi_szint.json", (21.0, 3.5), -35.0, 3.0, 5.0, 3.5),
}

# A szimulált környező hálózatok: (név, csatorna, sáv, jel dBm-ben).
# A saját hálózat szándékosan a zsúfolt 6-os csatornán van.
KORNYEZO_HALOZATOK = [
    ("Demo-WiFi", 6, 2.4, -55), ("Szomszed-1", 6, 2.4, -60), ("Szomszed-2", 6, 2.4, -68),
    ("Szomszed-3", 7, 2.4, -74), ("Kavezo", 1, 2.4, -75), ("Szomszed-4", 1, 2.4, -82),
    ("Nyomtato", 3, 2.4, -80), ("Szomszed-5", 11, 2.4, -84),
    ("Demo-WiFi", 36, 5.0, -62), ("Szomszed-1", 36, 5.0, -70), ("Szomszed-2", 44, 5.0, -80),
    ("Kavezo", 40, 5.0, -78), ("Szomszed-3", 100, 5.0, -85),
]


def demo_projekt(nev="lakas"):
    """Kész bemutató projekt és a hozzá tartozó szimulált mérő."""
    fajl, router, a, n, l, lepes = DEMOK[nev]
    alaprajz = alaprajz_betoltese(ADAT_MAPPA / fajl)
    igazi = Modell(router, a, n, l, 0.0, alaprajz)
    halozatok = [Halozat(ssid, dbm, csatorna, sav) for ssid, csatorna, sav, dbm in KORNYEZO_HALOZATOK]
    mero = SzimulaltMero(igazi.jel, halozatok)
    mero.modell = igazi      # a szimulált „igazi” router; a próba-router áthelyezheti

    # Mérési pontok rácson, kis véletlen eltolással, de a falaktól távol.
    veletlen = random.Random(42)
    projekt = Projekt(alaprajz, [], halozatok, router)
    x = lepes / 2
    while x < alaprajz.szelesseg_m:
        y = lepes / 2
        while y < alaprajz.magassag_m:
            px = round(x + veletlen.uniform(-lepes / 4, lepes / 4), 2)
            py = round(y + veletlen.uniform(-lepes / 4, lepes / 4), 2)
            if alaprajz.szoba_neve(px, py) and not alaprajz.falhoz_kozel(px, py):
                projekt.pontok.append(mero.pont_merese(px, py, varakozas=0))
            y += lepes
        x += lepes
    return projekt, mero


def router_athelyezese(mero, hely):
    """A demóban a szimulált routert áthelyezi: az új mérések már az új helyről jönnek."""
    regi = mero.modell
    mero.modell = Modell(hely, regi.a, regi.n, regi.l, 0.0, regi.alaprajz)
    mero.jel_fuggveny = mero.modell.jel


def demo_ujramerese(projekt, mero):
    """Az összes demópont újramérése ugyanott, a szimulált router mostani helyéről."""
    projekt.pontok = [mero.pont_merese(p.x, p.y, varakozas=0) for p in projekt.pontok]
    projekt.router = mero.modell.router
