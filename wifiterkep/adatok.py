"""Adatmodell és mentés: mérési pontok, környező hálózatok, projekt.

- A teljes projektet (alaprajz + pontok + hálózatok + routerhely) JSON-ba mentjük.
- A mérési pontok CSV-be is exportálhatók, hogy táblázatkezelőben megnyithatók
  legyenek. Pontosvesszőt használunk elválasztónak és UTF-8 BOM-ot, így a
  magyar Excel is jól nyitja meg; beolvasáskor a tizedesvesszőt is elfogadjuk.
"""

import csv
import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .alaprajz import Alaprajz, AlaprajzHiba

PROJEKT_VERZIO = 1


class AdatHiba(Exception):
    """Mentési vagy betöltési hiba, a felületen megjeleníthető üzenettel."""


@dataclass
class MeresiPont:
    """Egy mérési pont az alaprajzon: hely méterben és a mért jel dBm-ben."""

    x: float
    y: float
    dbm: float                  # a minták átlaga
    szoras: float = 0.0         # a minták szórása (dB)
    mintak_szama: int = 1
    idopont: str = ""           # ISO formátum, pl. 2026-11-04T18:30:00
    ssid: str = ""
    bssid: str = ""
    csatorna: int | None = None


@dataclass
class Halozat:
    """Egy környező wifi-hálózat (hozzáférési pont) a csatornaelemzéshez."""

    ssid: str
    bssid: str
    dbm: float
    csatorna: int
    sav_ghz: float              # 2.4 vagy 5


@dataclass
class Projekt:
    """Minden, ami egy felméréshez tartozik és együtt mentődik."""

    alaprajz: Alaprajz
    pontok: list[MeresiPont] = field(default_factory=list)
    halozatok: list[Halozat] = field(default_factory=list)
    router: tuple[float, float] | None = None  # a felhasználó által bejelölt routerhely
    sajat_ssid: str = ""                       # a csatornaelemzésből kizárt saját hálózat


# ---------------------------------------------------------------- JSON (projekt)

def projekt_mentese(projekt: Projekt, utvonal: str | Path) -> None:
    """A projekt mentése egyetlen, ember által is olvasható JSON-fájlba."""
    adat = {
        "verzio": PROJEKT_VERZIO,
        "alaprajz": projekt.alaprajz.szotar(),
        "pontok": [asdict(p) for p in projekt.pontok],
        "halozatok": [asdict(h) for h in projekt.halozatok],
        "router": list(projekt.router) if projekt.router else None,
        "sajat_ssid": projekt.sajat_ssid,
    }
    try:
        Path(utvonal).write_text(json.dumps(adat, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
    except OSError as hiba:
        raise AdatHiba(f"A projekt nem menthető: {hiba}") from hiba


def projekt_betoltese(utvonal: str | Path) -> Projekt:
    """Projekt betöltése JSON-ból; minden hibát AdatHiba-ként jelez."""
    try:
        adat = json.loads(Path(utvonal).read_text(encoding="utf-8"))
        router = adat.get("router")
        return Projekt(
            alaprajz=Alaprajz.szotarbol(adat["alaprajz"]),
            pontok=[MeresiPont(**p) for p in adat.get("pontok", [])],
            halozatok=[Halozat(**h) for h in adat.get("halozatok", [])],
            router=(float(router[0]), float(router[1])) if router else None,
            sajat_ssid=str(adat.get("sajat_ssid", "")),
        )
    except OSError as hiba:
        raise AdatHiba(f"A projektfájl nem olvasható: {hiba}") from hiba
    except json.JSONDecodeError as hiba:
        raise AdatHiba(f"A projektfájl nem érvényes JSON: {hiba}") from hiba
    except AlaprajzHiba as hiba:
        raise AdatHiba(str(hiba)) from hiba
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as hiba:
        raise AdatHiba(f"A projektfájl szerkezete hibás: {hiba!r}") from hiba


# ------------------------------------------------------------ CSV (mérési pontok)

CSV_OSZLOPOK = [f.name for f in fields(MeresiPont)]
KOTELEZO_OSZLOPOK = {"x", "y", "dbm"}


def _szam(szoveg: str) -> float:
    """Szám beolvasása tizedesponttal vagy tizedesvesszővel."""
    return float(szoveg.replace(",", "."))


def _pont_sorbol(sor: dict) -> MeresiPont:
    """Egy CSV-sorból (szótárból) MeresiPont; a hiányzó opcionális mezők alapértéket kapnak."""
    def ertek(kulcs: str, alap: str = "") -> str:
        return (sor.get(kulcs) or alap).strip()

    csatorna = ertek("csatorna")
    return MeresiPont(
        x=_szam(ertek("x")),
        y=_szam(ertek("y")),
        dbm=_szam(ertek("dbm")),
        szoras=_szam(ertek("szoras", "0")),
        mintak_szama=int(ertek("mintak_szama", "1")),
        idopont=ertek("idopont"),
        ssid=ertek("ssid"),
        bssid=ertek("bssid"),
        csatorna=int(csatorna) if csatorna else None,
    )


def pontok_exportja_csv(pontok: list[MeresiPont], utvonal: str | Path) -> None:
    """A mérési pontok kiírása CSV-be (egy pont egy sor)."""
    try:
        with open(utvonal, "w", encoding="utf-8-sig", newline="") as fajl:
            iro = csv.DictWriter(fajl, fieldnames=CSV_OSZLOPOK, delimiter=";")
            iro.writeheader()
            for pont in pontok:
                sor = asdict(pont)
                if sor["csatorna"] is None:
                    sor["csatorna"] = ""
                iro.writerow(sor)
    except OSError as hiba:
        raise AdatHiba(f"A CSV nem menthető: {hiba}") from hiba


def pontok_importja_csv(utvonal: str | Path) -> list[MeresiPont]:
    """Mérési pontok beolvasása CSV-ből; hibás sornál a sor számát is jelzi."""
    try:
        with open(utvonal, encoding="utf-8-sig", newline="") as fajl:
            olvaso = csv.DictReader(fajl, delimiter=";")
            hianyzo = KOTELEZO_OSZLOPOK - set(olvaso.fieldnames or [])
            if hianyzo:
                raise AdatHiba(f"Hiányzó oszlop(ok) a CSV-ben: {', '.join(sorted(hianyzo))}")
            pontok = []
            for sorszam, sor in enumerate(olvaso, start=2):  # az 1. sor a fejléc
                try:
                    pontok.append(_pont_sorbol(sor))
                except (ValueError, TypeError) as hiba:
                    raise AdatHiba(f"Hibás adat a CSV {sorszam}. sorában: {hiba}") from hiba
    except OSError as hiba:
        raise AdatHiba(f"A CSV nem olvasható: {hiba}") from hiba
    return pontok
