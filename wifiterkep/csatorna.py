"""Csatornaelemzés: melyik wifi-csatornán a legkisebb a környező hálózatok zavarása.

A módszer minden lehetséges csatornára kiszámolja, mekkora zavaró teljesítmény
éri a routert: az összes környező hálózat jelét mW-ra váltjuk, megszorozzuk a
csatornák átfedésével, és összeadjuk. mW-ban kell összegezni, mert a dBm
logaritmikus: két -70 dBm-es jel együtt -67 dBm, nem -140.

A hálózatok számolása helyett azért mérjük a teljesítményt, mert egy távoli,
alig hallható hálózat sokkal kevésbé zavar, mint egy erős szomszéd.
"""
from __future__ import annotations

from dataclasses import dataclass

from .adatok import Halozat
from .statisztika import ZAJSZINT_DBM, dbm_bol_mw, mw_bol_dbm

CSATORNAK_24 = list(range(1, 14))                   # Európában 1–13
AJANLOTT_24 = (1, 6, 11)                            # ezek nem fedik át egymást
CSATORNAK_5 = list(range(36, 65, 4)) + list(range(100, 141, 4))
DFS_CSATORNAK = set(range(52, 65, 4)) | set(range(100, 141, 4))
SAVSZELESSEG_MHZ = 20
# Ennyivel kell jobbnak lennie egy nem ajánlott csatornának, hogy mégis azt válasszuk.
JELENTOS_ELONY_DB = 3.0


@dataclass
class CsatornaEredmeny:
    """Egy csatorna zsúfoltsága."""
    csatorna: int
    sav_ghz: float
    interferencia_mw: float
    zavarok_szama: int          # hány hálózat fedi át a csatornát
    dfs: bool = False           # radarfigyelés kell: a router ideiglenesen csatornát válthat

    @property
    def interferencia_dbm(self) -> float:
        return mw_bol_dbm(self.interferencia_mw)


def kozepfrekvencia(csatorna: int, sav_ghz: float) -> int:
    """A csatorna középfrekvenciája MHz-ben; a wlan_api.frekvenciabol_csatorna() fordítottja."""
    if sav_ghz < 3:
        return 2484 if csatorna == 14 else 2407 + 5 * csatorna
    return (5000 if sav_ghz < 5.9 else 5950) + 5 * csatorna


def atfedes_24(csatorna1: int, csatorna2: int) -> float:
    """2,4 GHz: az átfedés a középfrekvenciák távolságával lineárisan csökken.

    A csatornák csak 5 MHz-re vannak egymástól, de 20 MHz szélesek, ezért a
    szomszédosak erősen zavarják egymást: 1 és 2 között 0,75 az átfedés, 1 és 6 között 0.
    """
    tav = abs(kozepfrekvencia(csatorna1, 2.4) - kozepfrekvencia(csatorna2, 2.4))
    return max(0.0, 1.0 - tav / SAVSZELESSEG_MHZ)


def _blokk(csatorna: int, szelesseg_mhz: int) -> tuple[int, int]:
    """Melyik 40 vagy 80 MHz-es blokkba esik egy 5 GHz-es csatorna (pl. 36–48 egy 80 MHz-es)."""
    alap = 149 if csatorna >= 149 else 100 if csatorna >= 100 else 36
    return alap, (csatorna - alap) // (szelesseg_mhz // 5)


def atfedes_5(csatorna1: int, csatorna2: int) -> float:
    """5 GHz: a 20 MHz-es csatornák nem fedik át egymást, de a szélesebbek igen.

    A szomszéd sávszélességét nem ismerjük, ezért becslést használunk: azonos
    csatorna 1, azonos 40 MHz-es blokk 0,5, azonos 80 MHz-es blokk 0,25.
    """
    if csatorna1 == csatorna2:
        return 1.0
    if _blokk(csatorna1, 40) == _blokk(csatorna2, 40):
        return 0.5
    if _blokk(csatorna1, 80) == _blokk(csatorna2, 80):
        return 0.25
    return 0.0


def zavaro_halozatok(halozatok: list[Halozat], sav_ghz: float, sajat_ssid: str = "") -> list[Halozat]:
    """Az adott sáv idegen hálózatai, rádiónként egyszer.

    A saját hálózatot kihagyjuk, mert az nem zavarja önmagát. Egy router gyakran több
    SSID-t sugároz (pl. eduroam és vendég) ugyanazon a rádión, ezek BSSID-je csak
    az első bájtban tér el: ezt egy zavarforrásnak vesszük, a legerősebb jelével.
    """
    radiok: dict[tuple, Halozat] = {}
    for h in halozatok:
        if h.sav_ghz != sav_ghz or (sajat_ssid and h.ssid == sajat_ssid):
            continue
        kulcs = (tuple(h.bssid.split(":")[1:]), h.csatorna)
        if kulcs not in radiok or h.dbm > radiok[kulcs].dbm:
            radiok[kulcs] = h
    return list(radiok.values())


def csatorna_elemzes(halozatok: list[Halozat], sav_ghz: float,
                     sajat_ssid: str = "") -> list[CsatornaEredmeny]:
    """Minden lehetséges csatorna zavarása az adott sávon (5 GHz-en a nem foglaltaké is)."""
    if sav_ghz == 2.4:
        jeloltek, atfedes = CSATORNAK_24, atfedes_24
    elif sav_ghz == 5.0:
        jeloltek, atfedes = CSATORNAK_5, atfedes_5
    else:
        raise ValueError(f"Nem támogatott sáv: {sav_ghz} GHz")

    zavarok = zavaro_halozatok(halozatok, sav_ghz, sajat_ssid)
    eredmeny = []
    for csatorna in jeloltek:
        reszek = [(atfedes(csatorna, h.csatorna), h.dbm) for h in zavarok]
        eredmeny.append(CsatornaEredmeny(
            csatorna=csatorna, sav_ghz=sav_ghz,
            interferencia_mw=sum(a * dbm_bol_mw(dbm) for a, dbm in reszek),
            zavarok_szama=sum(a > 0 for a, _ in reszek),
            dfs=csatorna in DFS_CSATORNAK,
        ))
    return eredmeny


def ajanlott_csatorna(eredmenyek: list[CsatornaEredmeny]) -> CsatornaEredmeny:
    """A legkevésbé zavart csatorna, az előnyben részesítettek közül, ha nincs sokkal jobb.

    2,4 GHz-en az 1, 6, 11 az előnyös (a köztes csatorna két tömböt is zavar), 5 GHz-en
    a DFS nélküliek. Másikat csak akkor ajánlunk, ha legalább 3 dB-lel (feleakkora
    zavar) jobb. A zajszintet hozzáadjuk, hogy a nulla zavarnál is legyen értelme az aránynak.
    """
    def ertek(e: CsatornaEredmeny) -> float:
        return e.interferencia_mw + dbm_bol_mw(ZAJSZINT_DBM)

    if eredmenyek[0].sav_ghz == 2.4:
        elonyos = [e for e in eredmenyek if e.csatorna in AJANLOTT_24]
    else:
        elonyos = [e for e in eredmenyek if not e.dfs]
    legjobb_elonyos = min(elonyos or eredmenyek, key=ertek)
    legjobb = min(eredmenyek, key=ertek)
    if ertek(legjobb_elonyos) >= ertek(legjobb) * 10 ** (JELENTOS_ELONY_DB / 10):
        return legjobb
    return legjobb_elonyos
