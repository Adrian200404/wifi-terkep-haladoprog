"""Wifi-jelerősség mérése a netsh paranccsal, és szimulált mérő a bemutatóhoz.

A mérés menete:
1. A `netsh wlan show interfaces` parancsot futtatjuk (subprocess).
2. A kimenet „Kulcs : érték” sorait reguláris kifejezéssel szótárba gyűjtjük.
3. A jelerősséget dBm-ben vesszük: elsősorban az Rssi sorból, ha az hiányzik,
   a wlanapi.dll-ből, végső esetben a százalékos értékből átváltva.
4. Egy ponton több mintát veszünk, és átlagot meg szórást számolunk, mert a
   wifi-jel másodpercről másodpercre ingadozik.

A feldolgozó függvények tiszta szövegen dolgoznak, ezért a tesztek valódi,
fájlba mentett netsh kimeneten futnak, wifi nélkül is.
"""
from __future__ import annotations

import random
import re
import subprocess
import sys
import threading
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from . import statisztika, wlan_api
from .adatok import Halozat, MeresiPont


class MeresiHiba(Exception):
    """A mérés nem sikerült: nincs wifi-adapter, nincs kapcsolat, vagy a parancs nem fut."""


class MeresMegszakitva(MeresiHiba):
    """A felhasználó leállította a mérést (a felület ezt nem hibaként jelzi)."""


@dataclass
class Kapcsolat:
    """A csatlakozott hálózat egy pillanatnyi állapota (egy minta)."""
    ssid: str
    bssid: str
    dbm: float
    csatorna: int | None = None
    sav_ghz: float | None = None
    sebesseg_mbps: float | None = None
    forras: str = ""            # a dBm forrása: "rssi", "wlan_api", "szazalek" vagy "szimulalt"


# --- A netsh kimenet feldolgozása ---

# Egy sor: „    Kulcs        : érték”. A kulcsban nincs kettőspont, az értékben
# lehet (a BSSID-ben is van), ezért az első szóközzel kezdődő „ :” a határ.
# A „There is 1 interface on the system:” sorra nem illik, mert ott nincs
# szóköz a kettőspont előtt.
_SOR_MINTA = re.compile(r"^\s*(?P<kulcs>[^:]+?)\s+:\s?(?P<ertek>.*?)\s*$")
_SZAM_MINTA = re.compile(r"[-+]?\d+(?:[.,]\d+)?")


def _sorok(szoveg: str):
    """(kulcs, érték) párok; a kulcs kisbetűs, a szóközök egységesítve."""
    for sor in szoveg.splitlines():
        talalat = _SOR_MINTA.match(sor)
        if talalat:
            kulcs = " ".join(talalat["kulcs"].lower().split())
            yield kulcs, talalat["ertek"]


def _szam(ertek: str | None) -> float | None:
    """Az első szám a szövegből: "80%" → 80.0, "2.4 GHz" → 2.4, hiányzónál None."""
    talalat = _SZAM_MINTA.search(ertek or "")
    return float(talalat.group().replace(",", ".")) if talalat else None


def _egesz(ertek: str | None) -> int | None:
    szam = _szam(ertek)
    return None if szam is None else int(szam)


def interfeszek_feldolgozasa(szoveg: str) -> list[dict[str, str]]:
    """A `netsh wlan show interfaces` kimenete: adapterenként egy szótár."""
    adapterek: list[dict[str, str]] = []
    for kulcs, ertek in _sorok(szoveg):
        if kulcs == "name":            # minden adapter blokkja a Name sorral kezdődik
            adapterek.append({})
        if adapterek:
            adapterek[-1][kulcs] = ertek
    return adapterek


def kapcsolat_kimenetbol(szoveg: str) -> Kapcsolat:
    """A csatlakozott adapter adatai a netsh kimenetből, vagy MeresiHiba."""
    adapterek = interfeszek_feldolgozasa(szoveg)
    if not adapterek:
        raise MeresiHiba("Nem található wifi-adapter (lehet, hogy ki van kapcsolva).")
    csatlakozott = [a for a in adapterek if a.get("state", "").lower() == "connected"]
    if not csatlakozott:
        raise MeresiHiba("A wifi-adapter nem csatlakozik hálózathoz.")
    adapter = csatlakozott[0]

    rssi = _egesz(adapter.get("rssi"))
    szazalek = _szam(adapter.get("signal"))
    if rssi is not None:
        dbm, forras = float(rssi), "rssi"
    elif szazalek is not None:
        dbm, forras = statisztika.szazalekbol_dbm(szazalek), "szazalek"
    else:
        raise MeresiHiba("A netsh kimenetében nincs jelerősség (Rssi vagy Signal sor).")

    return Kapcsolat(
        ssid=adapter.get("ssid", ""),
        bssid=adapter.get("ap bssid", adapter.get("bssid", "")).lower(),
        dbm=dbm,
        csatorna=_egesz(adapter.get("channel")),
        sav_ghz=_szam(adapter.get("band")),
        sebesseg_mbps=_szam(adapter.get("receive rate (mbps)")),
        forras=forras,
    )


def halozatok_feldolgozasa(szoveg: str) -> list[Halozat]:
    """A `netsh wlan show networks mode=bssid` kimenete: BSSID-nként egy Halozat.

    Egy SSID alatt több BSSID (hozzáférési pont, sáv) is lehet. Itt csak
    százalékos jel van, ezért a dBm átváltott, pontatlanabb érték.
    """
    bejegyzesek: list[tuple[str, dict[str, str]]] = []
    ssid, aktualis = "", None
    for kulcs, ertek in _sorok(szoveg):
        if re.fullmatch(r"ssid \d+", kulcs):
            ssid, aktualis = ertek, None
        elif re.fullmatch(r"bssid \d+", kulcs):
            aktualis = {"bssid": ertek.lower()}
            bejegyzesek.append((ssid, aktualis))
        elif aktualis is not None:
            aktualis[kulcs] = ertek

    halozatok = []
    for ssid, adat in bejegyzesek:
        szazalek, csatorna = _szam(adat.get("signal")), _egesz(adat.get("channel"))
        if szazalek is None or csatorna is None:
            continue                   # hiányos blokk: kihagyjuk
        sav = _szam(adat.get("band")) or (2.4 if csatorna <= 14 else 5.0)
        halozatok.append(Halozat(ssid=ssid, bssid=adat["bssid"], csatorna=csatorna,
                                 dbm=statisztika.szazalekbol_dbm(szazalek), sav_ghz=sav))
    return halozatok


def _dekodolas(nyers: bytes) -> str:
    """Az újabb Windows UTF-8-ban ír, a régebbi a konzol kódlapján (magyar gépen cp852)."""
    try:
        return nyers.decode("utf-8")
    except UnicodeDecodeError:
        return nyers.decode("oem", errors="replace")


def netsh_futtatasa(*argumentumok: str, idokorlat_s: float = 10.0) -> str:
    """`netsh wlan ...` futtatása; a kimenetet szövegként adja vissza."""
    if sys.platform != "win32":
        raise MeresiHiba("A valódi mérés csak Windows alatt működik (használd a demó módot).")
    try:
        eredmeny = subprocess.run(
            ["netsh", "wlan", *argumentumok], capture_output=True, timeout=idokorlat_s,
            creationflags=subprocess.CREATE_NO_WINDOW,   # ne villanjon fel konzolablak
        )
    except FileNotFoundError as hiba:
        raise MeresiHiba("A netsh parancs nem található.") from hiba
    except subprocess.TimeoutExpired as hiba:
        raise MeresiHiba(f"A netsh {idokorlat_s:g} másodperc alatt sem válaszolt.") from hiba
    szoveg = _dekodolas(eredmeny.stdout)
    if eredmeny.returncode != 0:
        # Pl. leállított WLAN AutoConfig szolgáltatás, vagy Windows 11-en hiányzó
        # helymeghatározási engedély: a netsh maga írja ki az okot.
        raise MeresiHiba(f"A netsh hibát jelzett: {szoveg.strip() or eredmeny.returncode}")
    return szoveg


# --- Mérők ---

class Mero:
    """A mérők közös része: egy ponton több mintát vesz, és összegzi őket.

    A leszármazottak csak a minta() és a kornyezo_halozatok() metódust adják meg,
    így a felület ugyanúgy kezeli a valódi és a szimulált mérőt.
    """

    def __init__(self, mintak_szama: int = 5, idokoz_s: float = 1.0):
        if mintak_szama < 1:
            raise ValueError("Legalább egy minta kell.")
        self.mintak_szama = mintak_szama
        self.idokoz_s = idokoz_s

    def minta(self, x: float, y: float) -> Kapcsolat:
        raise NotImplementedError

    def kornyezo_halozatok(self) -> list[Halozat]:
        raise NotImplementedError

    def pont_merese(self, x: float, y: float,
                    visszajelzes: Callable[[int, int], None] | None = None,
                    leallitas: threading.Event | None = None) -> MeresiPont:
        """N minta az (x, y) ponton, idokoz_s másodpercenként, átlaggal és szórással.

        visszajelzes(kesz, osszes): minden minta után, a folyamatjelzőhöz.
        leallitas: ha a felület beállítja, a várakozás azonnal megszakad.
        Egy-egy sikertelen minta nem rontja el a mérést; ha egyik sem sikerül,
        az utolsó hibát továbbadjuk.
        """
        esemeny = leallitas or threading.Event()
        mintak: list[Kapcsolat] = []
        utolso_hiba: MeresiHiba | None = None
        for i in range(self.mintak_szama):
            # Az Event.wait() alvás közben is figyeli a leállítást (a time.sleep nem).
            if (i > 0 and esemeny.wait(self.idokoz_s)) or esemeny.is_set():
                raise MeresMegszakitva("A mérés leállítva.")
            try:
                mintak.append(self.minta(x, y))
            except MeresiHiba as hiba:
                utolso_hiba = hiba
            if visszajelzes:
                visszajelzes(i + 1, self.mintak_szama)
        if not mintak:
            raise utolso_hiba or MeresiHiba("Nem sikerült mintát venni.")

        # Ha mérés közben a gép átkapcsolt egy másik hozzáférési pontra (roaming),
        # csak a leggyakoribb BSSID mintáit átlagoljuk, különben két AP jele keveredne.
        bssid = Counter(m.bssid for m in mintak).most_common(1)[0][0]
        mintak = [m for m in mintak if m.bssid == bssid]
        osszeg = statisztika.osszegzes(m.dbm for m in mintak)
        return MeresiPont(
            x=x, y=y, dbm=round(osszeg["atlag"], 1), szoras=round(osszeg["szoras"], 2),
            mintak_szama=osszeg["darab"], idopont=datetime.now().isoformat(timespec="seconds"),
            ssid=mintak[-1].ssid, bssid=bssid, csatorna=mintak[-1].csatorna,
        )


class JelMero(Mero):
    """Valódi mérés a gép wifi-adapterével (netsh + wlanapi.dll)."""

    def minta(self, x: float = 0.0, y: float = 0.0) -> Kapcsolat:
        kapcsolat = kapcsolat_kimenetbol(netsh_futtatasa("show", "interfaces"))
        if kapcsolat.forras == "szazalek":
            # A régebbi Windows nem írja ki az Rssi sort: a pontos dBm a wlanapi.dll-ből.
            try:
                pontos = next((h.dbm for h in wlan_api.bss_lista() if h.bssid == kapcsolat.bssid), None)
            except wlan_api.WlanApiHiba:
                pontos = None
            if pontos is not None:
                kapcsolat.dbm, kapcsolat.forras = pontos, "wlan_api"
        return kapcsolat

    def kornyezo_halozatok(self, friss_kereses: bool = True) -> list[Halozat]:
        """A környező hálózatok: elsősorban a wlanapi.dll-ből (dBm), különben netsh-ból (%)."""
        try:
            halozatok = wlan_api.bss_lista(friss_kereses=friss_kereses)
            if halozatok:
                return halozatok
        except wlan_api.WlanApiHiba:
            pass
        return halozatok_feldolgozasa(netsh_futtatasa("show", "networks", "mode=bssid"))


class SzimulaltMero(Mero):
    """Mérés wifi nélkül, a bemutatóhoz és a tesztekhez.

    A jelet egy kívülről kapott függvény adja: jel_fuggveny(x, y) → dBm (a
    bemutatóban ez a terjedési modell). Ehhez Gauss-zajt adunk, mert a valódi
    jel is ingadozik (többutas terjedés, mozgó emberek), így az átlag és a
    szórás ugyanúgy működik, mint valódi mérésnél.
    """

    def __init__(self, jel_fuggveny: Callable[[float, float], float],
                 halozatok: list[Halozat] | None = None, zaj_db: float = 2.0,
                 mintak_szama: int = 5, idokoz_s: float = 0.0, ssid: str = "Demo-WiFi",
                 bssid: str = "02:00:00:00:00:01", csatorna: int = 6, mag: int | None = None):
        super().__init__(mintak_szama, idokoz_s)
        self.jel_fuggveny = jel_fuggveny
        self.halozatok = list(halozatok or [])
        self.zaj_db = zaj_db
        self.ssid, self.bssid, self.csatorna = ssid, bssid, csatorna
        self._veletlen = random.Random(mag)   # rögzített mag → megismételhető demó

    def minta(self, x: float, y: float) -> Kapcsolat:
        dbm = float(self.jel_fuggveny(x, y)) + self._veletlen.gauss(0.0, self.zaj_db)
        return Kapcsolat(
            ssid=self.ssid, bssid=self.bssid, csatorna=self.csatorna,
            dbm=float(round(max(dbm, statisztika.ZAJSZINT_DBM))),  # a valódi Rssi is egész
            sav_ghz=2.4 if self.csatorna <= 14 else 5.0, forras="szimulalt",
        )

    def kornyezo_halozatok(self) -> list[Halozat]:
        return list(self.halozatok)
