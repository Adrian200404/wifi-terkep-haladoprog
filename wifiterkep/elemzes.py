"""Az összes számítás összefogása: egy projektből kész eredmény a felület számára.

A felület csak ezt a modult hívja, így a grafikus kód nem tartalmaz számítást,
és minden itt lévő lépés grafikus felület nélkül is tesztelhető.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from . import csatorna as csat
from . import interpolacio as ip
from . import modell as mod
from .adatok import MeresiPont, Projekt
from .statisztika import KUSZOB_ALAP_DBM, minosites, osszegzes, szam

MIN_PONT_ROUTERBECSLESHEZ = 6       # a helynek is van két ismeretlenje a három paraméteren felül
ROSSZ_ILLESZKEDES_DB = 6.0
SAVOK = (2.4, 5.0)


class ElemzesHiba(Exception):
    """Az elemzés nem végezhető el (például nincs mérési pont)."""


@dataclass
class Eredmeny:
    """Egy teljes elemzés eredménye, ebből rajzol a felület és készül a riport."""
    racs: ip.Racs
    terkep: np.ndarray
    modszer: str                                     # a ténylegesen használt módszer
    kuszob_dbm: float
    jel_osszegzes: dict
    lefedettseg: float                               # a küszöb feletti terület aránya (0–1)
    zonak: list[ip.GyengeZona]
    modell: mod.TerjedesiModell | None = None
    router_becsult: bool = False
    terv: mod.ElhelyezesiTerv | None = None
    csatornak: dict[float, list[csat.CsatornaEredmeny]] = field(default_factory=dict)
    ajanlasok: dict[float, csat.CsatornaEredmeny] = field(default_factory=dict)
    figyelmeztetesek: list[str] = field(default_factory=list)


def _egy_router_pontjai(pontok: list[MeresiPont]) -> list[MeresiPont]:
    """A leggyakoribb BSSID pontjai: a modell egyetlen routert feltételez."""
    bssid = Counter(p.bssid for p in pontok).most_common(1)[0][0]
    return [p for p in pontok if p.bssid == bssid]


def modell_illesztese(projekt: Projekt) -> tuple[mod.TerjedesiModell | None, list[str]]:
    """Modell illesztése a projektre; ha nem lehetséges, None és a magyarázat."""
    if not projekt.pontok:
        return None, ["Nincs mérési pont, ezért nincs terjedési modell."]
    pontok = _egy_router_pontjai(projekt.pontok)
    uzenetek = []
    if len(pontok) < len(projekt.pontok):
        uzenetek.append(f"A modell csak a leggyakoribb hozzáférési pont {len(pontok)} mérését "
                        f"használja a {len(projekt.pontok)}-ból.")
    xy, dbm = ip.tombok(pontok)
    try:
        if projekt.router is not None:
            modell = mod.illesztes(xy, dbm, projekt.router, projekt.alaprajz)
        elif len(pontok) >= MIN_PONT_ROUTERBECSLESHEZ:
            modell = mod.router_becslese(xy, dbm, projekt.alaprajz)
        else:
            uzenetek.append(f"A routerhely becsléséhez legalább {MIN_PONT_ROUTERBECSLESHEZ} "
                            "mérés kell, vagy jelöld be a routert.")
            return None, uzenetek
    except mod.ModellHiba as hiba:
        return None, uzenetek + [str(hiba)]
    if modell.rmse_db > ROSSZ_ILLESZKEDES_DB:
        uzenetek.append(f"A modell gyengén illeszkedik (±{szam(modell.rmse_db)} dB): "
                        "lehet, hogy rossz a routerhely, vagy több router van.")
    return modell, uzenetek


def teljes_elemzes(projekt: Projekt, modszer: str = "hibrid", kuszob_dbm: float = KUSZOB_ALAP_DBM,
                   router_db: int = 1, felbontas: int = 120, tervezessel: bool = True) -> Eredmeny:
    """Hőtérkép, gyenge zónák, modell, routerjavaslat és csatornaelemzés.

    Az elhelyezés-tervezés nagy alaprajzon másodpercekig tarthat. A tervezessel=False
    kihagyja, így a módszer vagy a küszöb váltásakor a térkép azonnal frissülhet.
    """
    if not projekt.pontok:
        raise ElemzesHiba("Az elemzéshez legalább egy mérési pont kell.")
    if modszer not in ip.MODSZEREK:
        raise ValueError(f"Ismeretlen módszer: {modszer}")

    modell, figyelmeztetesek = modell_illesztese(projekt)
    if modell is None and modszer in ("modell", "hibrid"):
        figyelmeztetesek.append(f"{ip.MODSZEREK[modszer]} helyett IDW készült, mert nincs modell.")
        modszer = "idw"

    alaprajz = projekt.alaprajz
    xy, dbm = ip.tombok(projekt.pontok)
    racs = ip.racs_keszitese(alaprajz.szelesseg_m, alaprajz.magassag_m, felbontas)
    terkep = ip.hoterkep(xy, dbm, racs, modszer, modell.becsles if modell else None, alaprajz)
    belul = ~np.isnan(terkep)

    eredmeny = Eredmeny(
        racs=racs, terkep=terkep, modszer=modszer, kuszob_dbm=kuszob_dbm,
        jel_osszegzes=osszegzes(dbm),
        lefedettseg=float(np.mean(terkep[belul] >= kuszob_dbm)) if belul.any() else 0.0,
        zonak=ip.gyenge_zonak(terkep, racs, kuszob_dbm, alaprajz),
        modell=modell, router_becsult=modell is not None and projekt.router is None,
        figyelmeztetesek=figyelmeztetesek,
    )
    if tervezessel and modell is not None:
        eredmeny.terv = mod.elhelyezes(alaprajz, modell, router_db, kuszob_dbm)
    for sav in SAVOK:
        if any(h.sav_ghz == sav for h in projekt.halozatok):
            eredmeny.csatornak[sav] = csat.csatorna_elemzes(projekt.halozatok, sav, projekt.sajat_ssid)
            eredmeny.ajanlasok[sav] = csat.ajanlott_csatorna(eredmeny.csatornak[sav])
    return eredmeny


def szoveges_riport(projekt: Projekt, e: Eredmeny) -> str:
    """Az eredmény emberi nyelven, a riport nézethez és a TXT-exporthoz."""
    jel = e.jel_osszegzes
    sorok = [
        f"Wi-Fi lefedettségi riport: {projekt.alaprajz.nev}", "",
        f"Mérési pontok: {jel['darab']} db, átlag {szam(jel['atlag'])} dBm ({minosites(jel['atlag'])}), "
        f"tartomány {jel['minimum']:.0f} … {jel['maximum']:.0f} dBm",
        f"Hőtérkép módszere: {ip.MODSZEREK[e.modszer]}",
        f"Lefedettség ({e.kuszob_dbm:.0f} dBm felett): {e.lefedettseg:.0%}",
    ]
    if e.modell:
        m = e.modell
        forras = "becsült" if e.router_becsult else "megadott"
        sorok.append(f"Terjedési modell: A = {szam(m.a_dbm)} dBm, n = {szam(m.n, 2)}, L = {szam(m.l_db)} dB/fal, "
                     f"hiba ±{szam(m.rmse_db)} dB, {forras} routerhely ({szam(m.router[0])}; {szam(m.router[1])}) m")

    sorok += ["", f"Gyenge zónák: {len(e.zonak)} db"]
    for z in e.zonak[:5]:
        hely = ", ".join(z.erintett_szobak[:3]) or "ismeretlen hely"
        sorok.append(f"  {szam(z.terulet_m2)} m², leggyengébb {z.legrosszabb_dbm:.0f} dBm: {hely}")

    if e.terv:
        helyek = ", ".join(f"({szam(x)}; {szam(y)})" for x, y in e.terv.routerek)
        sorok += ["", f"Routerjavaslat: {helyek} m, várható lefedettség {e.terv.lefedettseg[-1]:.0%}, "
                      f"leggyengébb pont {e.terv.leggyengebb_dbm:.0f} dBm"]

    for sav, ajanlas in e.ajanlasok.items():
        sajat = sorted({h.csatorna for h in projekt.halozatok
                        if h.sav_ghz == sav and projekt.sajat_ssid and h.ssid == projekt.sajat_ssid})
        jelenlegi = f" (jelenleg: {', '.join(map(str, sajat))})" if sajat else ""
        sorok.append(f"Ajánlott csatorna, {f"{sav:g}".replace(".", ",")} GHz: "
                     f"{ajanlas.csatorna}{jelenlegi}, "
                     f"{ajanlas.zavarok_szama} zavaró hálózat"
                     + (" (DFS-csatorna: radar észlelésekor a router csatornát vált)" if ajanlas.dfs else ""))

    if e.figyelmeztetesek:
        sorok += ["", "Megjegyzések:"] + [f"  {u}" for u in e.figyelmeztetesek]
    return "\n".join(sorok)
