"""Csatornaelemzés: melyik csatornán a legkisebb a környező hálózatok zavarása.

Minden csatornára összeadjuk a többi hálózat jelét, megszorozva azzal,
mennyire fedi át a két csatorna egymást. Az összeadás mW-ban történik,
mert a dBm logaritmikus: két -70 dBm-es jel együtt -67 dBm, nem -140.
"""
from .meres import dbm_bol_mw

CSATORNAK_24 = list(range(1, 14))                       # Európában 1–13
NEM_ATFEDOK_24 = [1, 6, 11]                              # ezek nem zavarják egymást
CSATORNAK_5 = [36, 40, 44, 48, 52, 56, 60, 64, 100, 104, 108, 112, 116, 120, 124, 128, 132, 136, 140]


def atfedes(csatorna1, csatorna2, sav_ghz):
    """Mennyire fedi át egymást két csatorna (0 = semennyire, 1 = teljesen).

    2,4 GHz-en a csatornák 5 MHz-re vannak egymástól, de 20 MHz szélesek,
    ezért a szomszédosak átfednek: átfedés = max(0, 1 − |különbség MHz-ben| / 20).
    5 GHz-en a csatornák nem fednek át, ott csak az azonos csatorna zavar.
    """
    if sav_ghz == 2.4:
        kulonbseg_mhz = abs(csatorna1 - csatorna2) * 5
        return max(0.0, 1 - kulonbseg_mhz / 20)
    return 1.0 if csatorna1 == csatorna2 else 0.0


def zavar_csatornankent(halozatok, sav_ghz, sajat_ssid=""):
    """Szótár: csatorna → a többi hálózat zavarása mW-ban. A saját hálózat nem számít."""
    jeloltek = CSATORNAK_24 if sav_ghz == 2.4 else CSATORNAK_5
    zavar = {}
    for csatorna in jeloltek:
        osszeg = 0.0
        for h in halozatok:
            if h.sav_ghz == sav_ghz and not (sajat_ssid and h.ssid == sajat_ssid):
                osszeg += atfedes(csatorna, h.csatorna, sav_ghz) * dbm_bol_mw(h.dbm)
        zavar[csatorna] = osszeg
    return zavar


def ajanlott_csatorna(zavar, sav_ghz):
    """A legkevésbé zavart csatorna. 2,4 GHz-en csak az 1, 6, 11 közül választunk,
    mert egy köztes csatorna két szomszédos hálózatot is zavarna."""
    if sav_ghz == 2.4:
        valaszthato = NEM_ATFEDOK_24
    else:
        valaszthato = list(zavar)
    return min(valaszthato, key=lambda csatorna: zavar[csatorna])
