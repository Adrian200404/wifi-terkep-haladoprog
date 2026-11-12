"""Mértékegység-átváltások és egyszerű statisztika a jelerősséghez.

Miért külön modul? A mérés, a hőtérkép, a modell és a csatornaelemzés is
ugyanezeket az átváltásokat használja, így egyetlen helyen kell karbantartani őket.
"""
from __future__ import annotations

import math
import statistics

# -67 dBm a videóhíváshoz és streaminghez általánosan ajánlott minimum.
KUSZOB_ALAP_DBM = -67.0

# Ennél gyengébb jelet gyakorlatilag nem lehet érzékelni.
ZAJSZINT_DBM = -100.0

# (alsó határ dBm-ben, megnevezés), az erősebbtől a gyengébb felé
JELSZINT_KATEGORIAK = [
    (-50.0, "Kiváló"),
    (-60.0, "Jó"),
    (-67.0, "Megfelelő"),
    (-75.0, "Gyenge"),
]


def szazalekbol_dbm(szazalek: float) -> float:
    """A Windows 0–100%-os jelminőségét dBm-re váltja.

    A Windows lineáris skálát használ: 0% ≈ -100 dBm és 100% ≈ -50 dBm.
    Csak akkor használjuk, ha a pontos dBm érték nem érhető el.
    """
    szazalek = min(max(float(szazalek), 0.0), 100.0)
    return szazalek / 2.0 - 100.0


def dbm_bol_szazalek(dbm: float) -> float:
    """A szazalekbol_dbm() fordítottja, 0 és 100 közé szorítva."""
    return min(max(2.0 * (dbm + 100.0), 0.0), 100.0)


def dbm_bol_mw(dbm):
    """dBm → milliwatt. Számra és numpy tömbre is működik.

    A dBm logaritmikus egység, ezért két jel teljesítményét nem lehet
    dBm-ben összeadni: előbb mW-ra kell váltani.
    """
    return 10.0 ** (dbm / 10.0)


def mw_bol_dbm(mw: float) -> float:
    """milliwatt → dBm. A nulla teljesítményt a zajszintnek vesszük."""
    if mw <= 0:
        return ZAJSZINT_DBM
    return max(10.0 * math.log10(mw), ZAJSZINT_DBM)


def szam(ertek: float, tizedes: int = 1) -> str:
    """Szám magyar írásmóddal, tizedesvesszővel: szam(-63.25) → "-63,2"."""
    return f"{ertek:.{tizedes}f}".replace(".", ",")


def minosites(dbm: float) -> str:
    """Szöveges minősítés a jelszinthez (pl. -63 dBm → "Megfelelő")."""
    for also_hatar, nev in JELSZINT_KATEGORIAK:
        if dbm >= also_hatar:
            return nev
    return "Nagyon gyenge"


def osszegzes(ertekek) -> dict:
    """Átlag, szórás, minimum, maximum és darabszám egy mérési sorozatra."""
    ertekek = [float(e) for e in ertekek]
    if not ertekek:
        raise ValueError("Üres mérési sorozatból nem lehet statisztikát számolni.")
    return {
        "atlag": statistics.fmean(ertekek),
        "szoras": statistics.pstdev(ertekek) if len(ertekek) > 1 else 0.0,
        "minimum": min(ertekek),
        "maximum": max(ertekek),
        "darab": len(ertekek),
    }
