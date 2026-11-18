"""Adatszerkezetek és mentés: mérési pont, hálózat, projekt.

A projektet (alaprajz + mérések) egyetlen JSON-fájlba mentjük,
a méréseket CSV-be is ki lehet írni (pl. Excelhez).
"""
import csv
import json
from dataclasses import asdict, dataclass, field

from .alaprajz import AlaprajzHiba, alaprajz_szotarbol


class AdatHiba(Exception):
    """A projektfájl nem olvasható, nem írható, vagy hibás."""


@dataclass
class MeresiPont:
    """Egy mérés eredménye az alaprajz egy pontján."""
    x: float              # méter, balról
    y: float              # méter, felülről
    dbm: float            # a minták átlaga
    szoras: float = 0.0   # a minták szórása (dB)
    ssid: str = ""        # a mért hálózat neve


@dataclass
class Halozat:
    """Egy környező wifi-hálózat a csatornaelemzéshez."""
    ssid: str
    dbm: float
    csatorna: int
    sav_ghz: float        # 2.4 vagy 5.0


@dataclass
class Projekt:
    """Egy felmérés: alaprajz, mérések, környező hálózatok, a router helye."""
    alaprajz: object
    pontok: list = field(default_factory=list)
    halozatok: list = field(default_factory=list)
    router: tuple = None  # (x, y), ha a felhasználó bejelölte


def projekt_mentese(projekt, fajlnev):
    """A projekt mentése egy JSON-fájlba."""
    adat = {
        "alaprajz": projekt.alaprajz.szotar(),
        "pontok": [asdict(p) for p in projekt.pontok],
        "halozatok": [asdict(h) for h in projekt.halozatok],
        "router": projekt.router,
    }
    try:
        with open(fajlnev, "w", encoding="utf-8") as fajl:
            json.dump(adat, fajl, ensure_ascii=False, indent=2)
    except OSError as hiba:
        raise AdatHiba(f"Nem sikerült menteni: {hiba}")


def projekt_betoltese(fajlnev):
    """Projekt betöltése JSON-ból. Minden hibát AdatHiba-ként jelez."""
    try:
        with open(fajlnev, encoding="utf-8") as fajl:
            adat = json.load(fajl)
        alaprajz = alaprajz_szotarbol(adat["alaprajz"])
        # Csak az ismert mezőket olvassuk ki, így a régebbi fájlok is betölthetők.
        pontok = [MeresiPont(p["x"], p["y"], p["dbm"], p.get("szoras", 0.0), p.get("ssid", ""))
                  for p in adat["pontok"]]
        halozatok = [Halozat(h["ssid"], h["dbm"], h["csatorna"], h["sav_ghz"])
                     for h in adat.get("halozatok", [])]
        router = tuple(adat["router"]) if adat.get("router") else None
    except (OSError, ValueError, KeyError, TypeError, AlaprajzHiba) as hiba:
        raise AdatHiba(f"A projektfájl nem olvasható: {hiba}")
    return Projekt(alaprajz, pontok, halozatok, router)


def pontok_csv_be(pontok, fajlnev):
    """A mérési pontok kiírása CSV-be (pontosvesszővel, hogy az Excel is jól nyissa)."""
    try:
        with open(fajlnev, "w", newline="", encoding="utf-8-sig") as fajl:
            iro = csv.writer(fajl, delimiter=";")
            iro.writerow(["x", "y", "dbm", "szoras", "ssid"])
            for p in pontok:
                iro.writerow([p.x, p.y, p.dbm, p.szoras, p.ssid])
    except OSError as hiba:
        raise AdatHiba(f"Nem sikerült menteni: {hiba}")
