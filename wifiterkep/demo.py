"""Bemutató projektek szimulált mérésekkel, valódi wifi nélkül.

A két minta alaprajzhoz ismert „igazi” modellt rendelünk, és ebből szimulált
mérővel állítunk elő pontokat. Mivel a helyes válasz ismert, a bemutatón látszik,
hogy az algoritmusok visszakapják-e. Rögzített véletlenmaggal minden futás ugyanazt adja.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .adatok import Halozat, Projekt
from .alaprajz import alaprajz_betoltese
from .interpolacio import racs_keszitese
from .meres import SzimulaltMero
from .modell import TerjedesiModell

ADAT_MAPPA = Path(__file__).resolve().parent.parent / "adatok"
DEMO_SSID = "Demo-WiFi"


@dataclass(frozen=True)
class DemoBeallitas:
    fajl: str
    router: tuple[float, float]     # szándékosan nem ideális hely, hogy legyen mit javítani
    a_dbm: float
    n: float
    l_db: float
    pont_lepes_m: float             # a mérési pontok rácsának lépésköze


DEMOK = {
    "lakas": DemoBeallitas("minta_lakas.json", (1.0, 1.0), -38.0, 2.8, 6.0, 1.5),
    "oktatasi": DemoBeallitas("minta_oktatasi_szint.json", (21.0, 3.5), -35.0, 3.0, 5.0, 3.5),
}

# (SSID, csatorna, sáv, dBm): a saját hálózat a zsúfolt 6-os csatornán van.
_KORNYEZET = [
    (DEMO_SSID, 6, 2.4, -55), ("Szomszed-1", 6, 2.4, -60), ("Szomszed-2", 6, 2.4, -68),
    ("Szomszed-3", 7, 2.4, -74), ("Kavezo-Vendeg", 1, 2.4, -75), ("Szomszed-4", 1, 2.4, -82),
    ("Nyomtato-DIRECT", 3, 2.4, -80), ("Szomszed-5", 11, 2.4, -84),
    (DEMO_SSID, 36, 5.0, -62), ("Szomszed-1", 36, 5.0, -70), ("Szomszed-2", 44, 5.0, -80),
    ("Szomszed-3", 100, 5.0, -85), ("Kavezo-Vendeg", 40, 5.0, -78),
]


def _falaktol_eltolva(alaprajz, xy: np.ndarray, tav_m: float = 0.4) -> list[tuple[float, float]]:
    """A falhoz túl közeli pontokat beljebb tolja a szobájukba, mert falra nem mérünk."""
    helyek = []
    for x, y in xy:
        szoba = next((s for s in alaprajz.szobak if s.tartalmazza(x, y)), None)
        if szoba is not None:
            helyek.append((round(float(np.clip(x, szoba.x + tav_m, szoba.x + szoba.szelesseg - tav_m)), 2),
                           round(float(np.clip(y, szoba.y + tav_m, szoba.y + szoba.magassag - tav_m)), 2)))
    return helyek


def demo_halozatok() -> list[Halozat]:
    """A szimulált környező hálózatok, mindegyik külön rádióval."""
    return [Halozat(ssid=ssid, bssid=f"02:aa:bb:cc:dd:{i:02x}", dbm=float(dbm), csatorna=csatorna,
                    sav_ghz=sav)
            for i, (ssid, csatorna, sav, dbm) in enumerate(_KORNYEZET)]


def demo_projekt(nev: str = "lakas", router_ismert: bool = True,
                 mag: int = 42) -> tuple[Projekt, SzimulaltMero]:
    """Kész bemutató projekt és a hozzá tartozó mérő (kattintásra is lehet vele „mérni”).

    A pontok rácson vannak, kis véletlen eltolással, hogy ne falak mentén sorakozzanak.
    A mérő várakozás nélkül fut; a felület állíthatja be az idokoz_s értéket.
    """
    if nev not in DEMOK:
        raise ValueError(f"Ismeretlen demó: {nev} (lehetséges: {', '.join(DEMOK)})")
    beallitas = DEMOK[nev]
    alaprajz = alaprajz_betoltese(ADAT_MAPPA / beallitas.fajl)
    igazi = TerjedesiModell(beallitas.router, beallitas.a_dbm, beallitas.n, beallitas.l_db,
                            alaprajz=alaprajz)
    halozatok = demo_halozatok()
    mero = SzimulaltMero(igazi.jel, halozatok=halozatok, ssid=DEMO_SSID, csatorna=6, mag=mag)

    veletlen = np.random.default_rng(mag)
    lepes = beallitas.pont_lepes_m
    helyek = racs_keszitese(alaprajz.szelesseg_m, alaprajz.magassag_m, lepes=lepes).pontok()
    helyek = helyek + veletlen.uniform(-lepes / 4, lepes / 4, helyek.shape)
    pontok = [mero.pont_merese(x, y) for x, y in _falaktol_eltolva(alaprajz, helyek)]

    projekt = Projekt(alaprajz=alaprajz, pontok=pontok, halozatok=halozatok,
                      router=beallitas.router if router_ismert else None, sajat_ssid=DEMO_SSID)
    return projekt, mero
