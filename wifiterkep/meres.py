"""Wifi-jelerősség mérése a Windows netsh parancsával, és szimulált mérő a demóhoz.

A mérés menete:
1. lefuttatjuk a `netsh wlan show interfaces` parancsot,
2. a kimenet „Kulcs : érték” sorait szótárba tesszük,
3. kiolvassuk a jelerősséget dBm-ben,
4. egy ponton 5 mintát veszünk, és átlagot meg szórást számolunk,
   mert a wifi-jel folyamatosan ingadozik.
"""
import math
import random
import statistics
import subprocess
import sys
import time

from .adatok import Halozat, MeresiPont

ZAJSZINT_DBM = -100.0   # ennél gyengébb jelet gyakorlatilag nem lehet érzékelni


class MeresiHiba(Exception):
    """A mérés nem sikerült (nincs wifi, nincs kapcsolat, nem fut a parancs)."""


# --- Mértékegységek ---

def szazalekbol_dbm(szazalek):
    """A Windows 0–100%-os jelminőségét dBm-re váltja: 0% ≈ -100 dBm, 100% ≈ -50 dBm."""
    return szazalek / 2 - 100


def dbm_bol_mw(dbm):
    """dBm → milliwatt. A dBm logaritmikus, ezért jeleket csak mW-ban lehet összeadni."""
    return 10 ** (dbm / 10)


def mw_bol_dbm(mw):
    """milliwatt → dBm (a nulla teljesítmény a zajszint)."""
    if mw <= 0:
        return ZAJSZINT_DBM
    return max(10 * math.log10(mw), ZAJSZINT_DBM)


def minosites(dbm):
    """Szöveges minősítés a jelszinthez."""
    if dbm >= -50:
        return "kiváló"
    if dbm >= -60:
        return "jó"
    if dbm >= -67:
        return "megfelelő"
    if dbm >= -75:
        return "gyenge"
    return "nagyon gyenge"


# --- A netsh kimenetének feldolgozása ---

def netsh_futtatasa(*parameterek):
    """Lefuttatja a `netsh wlan ...` parancsot, és visszaadja a kimenetét szövegként."""
    if sys.platform != "win32":
        raise MeresiHiba("A valódi mérés csak Windowson működik, használd a demót.")
    try:
        eredmeny = subprocess.run(["netsh", "wlan", *parameterek], capture_output=True,
                                  timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired) as hiba:
        raise MeresiHiba(f"A netsh parancs nem futott le: {hiba}")
    # Az újabb Windows UTF-8-ban ír, a régebbi a magyar konzol kódlapján (cp852).
    try:
        szoveg = eredmeny.stdout.decode("utf-8")
    except UnicodeDecodeError:
        szoveg = eredmeny.stdout.decode("cp852", errors="replace")
    if eredmeny.returncode != 0:
        raise MeresiHiba(f"A netsh hibát jelzett: {szoveg.strip()}")
    return szoveg


def kulcs_ertek(sor):
    """Egy „    Kulcs   : érték” sorból (kulcs, érték) pár, kisbetűs kulccsal.

    Csak az első kettőspontnál vágunk, mert az értékben is lehet kettőspont
    (pl. a BSSID: 00:24:6c:b2:4a:b0).
    """
    kulcs, _, ertek = sor.partition(":")
    return kulcs.strip().lower(), ertek.strip()


def kapcsolat_adatai(szoveg):
    """A `netsh wlan show interfaces` kimenetéből: (hálózat neve, jel dBm-ben)."""
    adatok = {}
    for sor in szoveg.splitlines():
        if ":" in sor:
            kulcs, ertek = kulcs_ertek(sor)
            adatok[kulcs] = ertek

    if "state" not in adatok:
        raise MeresiHiba("Nem található wifi-adapter (lehet, hogy ki van kapcsolva).")
    if adatok["state"] != "connected":
        raise MeresiHiba("A wifi-adapter nem csatlakozik hálózathoz.")

    # Elsősorban a pontos Rssi sort használjuk; ha nincs, a százalékot váltjuk át.
    if "rssi" in adatok:
        dbm = float(adatok["rssi"])
    elif "signal" in adatok:
        dbm = szazalekbol_dbm(float(adatok["signal"].rstrip("% ")))
    else:
        raise MeresiHiba("A netsh kimenetében nincs jelerősség.")
    return adatok.get("ssid", ""), dbm


def halozatok_kimenetbol(szoveg):
    """A `netsh wlan show networks mode=bssid` kimenetéből a látható hálózatok listája.

    Egy hálózatnévhez (SSID) több hozzáférési pont (BSSID) is tartozhat;
    mindegyik külön elem lesz.
    """
    halozatok = []
    ssid = ""
    aktualis = None        # a most olvasott hozzáférési pont adatai
    for sor in szoveg.splitlines():
        if ":" not in sor:
            continue
        kulcs, ertek = kulcs_ertek(sor)
        if kulcs.startswith("ssid "):          # új hálózat, pl. „SSID 3 : nje”
            ssid = ertek
        elif kulcs.startswith("bssid "):       # új hozzáférési pont ezen a hálózaton
            aktualis = {"ssid": ssid}
            halozatok.append(aktualis)
        elif aktualis is not None:
            aktualis[kulcs] = ertek

    eredmeny = []
    for h in halozatok:
        if "signal" in h and "channel" in h and "band" in h:
            dbm = szazalekbol_dbm(float(h["signal"].rstrip("% ")))
            sav = float(h["band"].split()[0])      # „2.4 GHz” → 2.4
            eredmeny.append(Halozat(h["ssid"], dbm, int(h["channel"]), sav))
    return eredmeny


# --- Mérők ---

class Mero:
    """A mérők közös része: egy ponton több mintát vesz, és átlagolja őket."""

    def minta(self, x, y):
        """Egy minta: (hálózat neve, jel dBm-ben). A leszármazottak adják meg."""
        raise NotImplementedError

    def kornyezo_halozatok(self):
        """A látható hálózatok listája. A leszármazottak adják meg."""
        raise NotImplementedError

    def pont_merese(self, x, y, mintak_szama=5, varakozas=1.0):
        """Mérés az (x, y) ponton: mintak_szama minta, köztük varakozas másodperc."""
        jelek = []
        ssid = ""
        for i in range(mintak_szama):
            if i > 0:
                time.sleep(varakozas)
            ssid, dbm = self.minta(x, y)
            jelek.append(dbm)
        atlag = statistics.mean(jelek)
        szoras = statistics.pstdev(jelek)
        return MeresiPont(x, y, round(atlag, 1), round(szoras, 2), ssid)


class ValodiMero(Mero):
    """Valódi mérés a gép wifi-adapterével, a netsh paranccsal."""

    def minta(self, x, y):
        """Egy minta a netsh paranccsal: (hálózat neve, jel dBm-ben)."""
        return kapcsolat_adatai(netsh_futtatasa("show", "interfaces"))

    def kornyezo_halozatok(self):
        """A látható hálózatok a netsh paranccsal."""
        return halozatok_kimenetbol(netsh_futtatasa("show", "networks", "mode=bssid"))


class SzimulaltMero(Mero):
    """Mérés wifi nélkül, a demóhoz.

    A jelet egy függvény adja (a demóban a fizikai modell), ehhez véletlen zajt
    adunk, mert a valódi jel is ingadozik.
    """

    def __init__(self, jel_fuggveny, halozatok, ssid="Demo-WiFi", zaj_db=2.0, mag=42):
        """jel_fuggveny(x, y) adja a jelet; halozatok: a szimulált környező hálózatok."""
        self.jel_fuggveny = jel_fuggveny
        self.halozatok = halozatok
        self.ssid = ssid
        self.zaj_db = zaj_db
        self.veletlen = random.Random(mag)    # rögzített mag → mindig ugyanaz a demó

    def minta(self, x, y):
        """Egy szimulált minta: a modell jele plusz véletlen zaj."""
        dbm = float(self.jel_fuggveny(x, y)) + self.veletlen.gauss(0, self.zaj_db)
        return self.ssid, round(max(dbm, ZAJSZINT_DBM))

    def kornyezo_halozatok(self):
        """A demó előre megadott hálózatai."""
        return list(self.halozatok)
