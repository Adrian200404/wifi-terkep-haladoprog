"""Hőtérkép: a jelerősség becslése az alaprajz minden pontjára.

Csak néhány tucat pontban mérünk, a térképhez viszont mindenhol kell érték.
Két módszer van:
- IDW (inverz távolsággal súlyozás): a közeli mérések többet számítanak;
- fizikai modell: a betanított terjedési modell (modell.py) becslése.
"""
import numpy as np


def racs(alaprajz, felbontas=100):
    """Szabályos rács az alaprajzon. Visszaadja a cellák középpontjait két 2D tömbben.

    A hosszabbik oldal mentén `felbontas` cella van.
    """
    lepes = max(alaprajz.szelesseg_m, alaprajz.magassag_m) / felbontas
    xek = np.arange(lepes / 2, alaprajz.szelesseg_m, lepes)
    yok = np.arange(lepes / 2, alaprajz.magassag_m, lepes)
    X, Y = np.meshgrid(xek, yok)       # X[sor, oszlop], Y[sor, oszlop]
    return X, Y


def idw(pontok, X, Y, hatvany=2):
    """Inverz távolsággal súlyozott átlag (Shepard-módszer).

        becslés = Σ (súly · mért érték) / Σ súly,   súly = 1 / távolság²

    A kétszer olyan messze lévő mérés negyed akkora súlyt kap.
    """
    szamlalo = np.zeros_like(X)
    nevezo = np.zeros_like(X)
    for p in pontok:
        tavolsag = np.hypot(X - p.x, Y - p.y)
        tavolsag = np.maximum(tavolsag, 0.01)     # nullával nem osztunk
        suly = 1 / tavolsag ** hatvany
        szamlalo += suly * p.dbm
        nevezo += suly
    return szamlalo / nevezo


def epuleten_kivul_ures(alaprajz, X, Y, terkep):
    """Az épületen kívüli cellák NaN értéket kapnak (a rajzon átlátszók lesznek)."""
    belul = np.zeros(X.shape, dtype=bool)
    for s in alaprajz.szobak:
        belul |= (X >= s.x) & (X <= s.x + s.szelesseg) & (Y >= s.y) & (Y <= s.y + s.magassag)
    terkep = terkep.copy()
    terkep[~belul] = np.nan
    return terkep


def lefedettseg(terkep, kuszob_dbm):
    """Az épület hányad részén éri el a jel a küszöböt (0–1)."""
    ertekek = terkep[~np.isnan(terkep)]
    return float(np.mean(ertekek >= kuszob_dbm))


def szobak_atlaga(alaprajz, X, Y, terkep):
    """Szobánként a becsült átlagjel, a leggyengébbtől a legerősebbig."""
    eredmeny = []
    for s in alaprajz.szobak:
        bent = (X >= s.x) & (X <= s.x + s.szelesseg) & (Y >= s.y) & (Y <= s.y + s.magassag)
        eredmeny.append((s.nev, float(np.nanmean(terkep[bent]))))
    eredmeny.sort(key=lambda par: par[1])
    return eredmeny
