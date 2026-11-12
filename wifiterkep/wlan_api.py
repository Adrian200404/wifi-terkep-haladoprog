"""A Windows Native Wi-Fi könyvtárának (wlanapi.dll) hívása ctypes-szal.

Miért kell a netsh mellé? A `netsh wlan show networks` a környező hálózatoknál
csak 0–100%-os jelminőséget ad, ezt dBm-re váltva akár 5–10 dB a hiba. A
wlanapi.dll WLAN_BSS_ENTRY szerkezetének `lRssi` mezője viszont a meghajtó
által mért valódi dBm érték, minden látható hozzáférési pontra (BSS-re).

A ctypes a Python beépített modulja, így nincs szükség külső csomagra. A C
szerkezeteket ctypes.Structure osztályokkal írjuk le, mezőről mezőre a
Microsoft dokumentációja (wlanapi.h) alapján.
"""
from __future__ import annotations

import ctypes
import sys
import time
from contextlib import contextmanager
from ctypes import wintypes

from .adatok import Halozat


class WlanApiHiba(Exception):
    """A wlanapi.dll nem érhető el, vagy egy hívása hibakódot adott."""


# --- A C szerkezetek leírása (wlanapi.h, windot11.h) ---

class _GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class _DOT11_SSID(ctypes.Structure):
    _fields_ = [("uSSIDLength", wintypes.ULONG), ("ucSSID", ctypes.c_ubyte * 32)]


class _WLAN_INTERFACE_INFO(ctypes.Structure):
    _fields_ = [("InterfaceGuid", _GUID),
                ("strInterfaceDescription", ctypes.c_wchar * 256),
                ("isState", wintypes.DWORD)]


class _WLAN_RATE_SET(ctypes.Structure):
    _fields_ = [("uRateSetLength", wintypes.ULONG), ("usRateSet", wintypes.USHORT * 126)]


class _WLAN_BSS_ENTRY(ctypes.Structure):
    _fields_ = [
        ("dot11Ssid", _DOT11_SSID),
        ("uPhyId", wintypes.ULONG),
        ("dot11Bssid", ctypes.c_ubyte * 6),
        ("dot11BssType", wintypes.DWORD),
        ("dot11BssPhyType", wintypes.DWORD),
        ("lRssi", wintypes.LONG),                 # a jelerősség dBm-ben
        ("uLinkQuality", wintypes.ULONG),         # ugyanez 0–100%-ban
        ("bInRegDomain", ctypes.c_ubyte),
        ("usBeaconPeriod", wintypes.USHORT),
        ("ullTimestamp", ctypes.c_ulonglong),
        ("ullHostTimestamp", ctypes.c_ulonglong),
        ("usCapabilityInformation", wintypes.USHORT),
        ("ulChCenterFrequency", wintypes.ULONG),  # középfrekvencia kHz-ben
        ("wlanRateSet", _WLAN_RATE_SET),
        ("ulIeOffset", wintypes.ULONG),
        ("ulIeSize", wintypes.ULONG),
    ]


# Mindkét lista két DWORD fejléccel kezdődik (darabszám és egy másik mező),
# utána jön a tömb. A BSS-bejegyzés 8 bájtra igazított, ez is pont 8 bájt.
_FEJLEC_MERET = 8
_ALLAPOT_CSATLAKOZVA = 1      # wlan_interface_state_connected
_DOT11_BSS_TYPE_ANY = 3
_WLAN_API_VERZIO = 2          # Windows Vista óta


def frekvenciabol_csatorna(mhz: int) -> tuple[int, float] | None:
    """Középfrekvencia (MHz) → (csatornaszám, sáv GHz-ben), pl. 2462 → (11, 2.4).

    A csatornák 5 MHz-enként követik egymást: 2,4 GHz-en f = 2407 + 5·n
    (kivétel a japán 14-es csatorna, 2484 MHz), 5 GHz-en f = 5000 + 5·n,
    6 GHz-en f = 5950 + 5·n (kivétel a 2-es csatorna, 5935 MHz).
    """
    if 2400 <= mhz < 2500:
        return (14 if mhz == 2484 else round((mhz - 2407) / 5)), 2.4
    if 4900 <= mhz < 5925:
        return round((mhz - 5000) / 5), 5.0
    if 5925 <= mhz < 7125:
        return (2 if mhz == 5935 else round((mhz - 5950) / 5)), 6.0
    return None


_dll = None


def _konyvtar():
    """Betölti a wlanapi.dll-t (egyszer), és megadja a függvények típusait."""
    global _dll
    if _dll is not None:
        return _dll
    if sys.platform != "win32":
        raise WlanApiHiba("A wlanapi.dll csak Windows alatt érhető el.")
    try:
        dll = ctypes.WinDLL("wlanapi.dll")
    except OSError as hiba:
        raise WlanApiHiba(f"A wlanapi.dll nem tölthető be: {hiba}") from hiba

    # Típusok megadása nélkül a ctypes 64 bites gépen elronthatja a mutatókat.
    mutato = ctypes.POINTER(ctypes.c_void_p)
    dll.WlanOpenHandle.argtypes = [wintypes.DWORD, ctypes.c_void_p,
                                   ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.HANDLE)]
    dll.WlanCloseHandle.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    dll.WlanEnumInterfaces.argtypes = [wintypes.HANDLE, ctypes.c_void_p, mutato]
    dll.WlanScan.argtypes = [wintypes.HANDLE, ctypes.POINTER(_GUID),
                             ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    dll.WlanGetNetworkBssList.argtypes = [wintypes.HANDLE, ctypes.POINTER(_GUID), ctypes.c_void_p,
                                          wintypes.DWORD, wintypes.BOOL, ctypes.c_void_p, mutato]
    dll.WlanFreeMemory.argtypes = [ctypes.c_void_p]
    dll.WlanFreeMemory.restype = None
    for nev in ("WlanOpenHandle", "WlanCloseHandle", "WlanEnumInterfaces",
                "WlanScan", "WlanGetNetworkBssList"):
        getattr(dll, nev).restype = wintypes.DWORD
    _dll = dll
    return dll


def _ellenoriz(kod: int, muvelet: str) -> None:
    """A wlanapi függvényei 0-t adnak siker esetén, különben Windows-hibakódot."""
    if kod != 0:
        raise WlanApiHiba(f"{muvelet} sikertelen (Windows-hibakód: {kod}).")


@contextmanager
def _munkamenet():
    """Megnyitja a wlanapi kapcsolatot, és a végén mindenképp lezárja."""
    dll = _konyvtar()
    kezelo = wintypes.HANDLE()
    verzio = wintypes.DWORD()
    _ellenoriz(dll.WlanOpenHandle(_WLAN_API_VERZIO, None, ctypes.byref(verzio),
                                  ctypes.byref(kezelo)), "WlanOpenHandle")
    try:
        yield dll, kezelo
    finally:
        dll.WlanCloseHandle(kezelo, None)


def _aktiv_interfesz(dll, kezelo) -> _GUID:
    """A wifi-adapter azonosítója; ha több van, a csatlakozott az elsődleges."""
    lista = ctypes.c_void_p()
    _ellenoriz(dll.WlanEnumInterfaces(kezelo, None, ctypes.byref(lista)), "WlanEnumInterfaces")
    try:
        darab = wintypes.DWORD.from_address(lista.value).value
        if darab == 0:
            raise WlanApiHiba("Nincs wifi-adapter a gépen.")
        tomb = (_WLAN_INTERFACE_INFO * darab).from_address(lista.value + _FEJLEC_MERET)
        valasztott = next((i for i in tomb if i.isState == _ALLAPOT_CSATLAKOZVA), tomb[0])
        # Másolat kell, mert a lista memóriáját mindjárt felszabadítjuk.
        return _GUID.from_buffer_copy(valasztott.InterfaceGuid)
    finally:
        dll.WlanFreeMemory(lista)


def bss_lista(friss_kereses: bool = False, varakozas_s: float = 3.0) -> list[Halozat]:
    """Az összes látható hozzáférési pont SSID-vel, BSSID-vel, dBm-mel és csatornával.

    friss_kereses=True esetén előbb új keresést (WlanScan) indít. A keresés a
    háttérben fut, a Windows kb. 2–4 másodperc alatt frissíti a listát, ezért
    ennyit várunk. Enélkül a Windows által legutóbb gyűjtött listát kapjuk.
    """
    with _munkamenet() as (dll, kezelo):
        guid = _aktiv_interfesz(dll, kezelo)
        if friss_kereses:
            _ellenoriz(dll.WlanScan(kezelo, ctypes.byref(guid), None, None, None), "WlanScan")
            time.sleep(varakozas_s)

        lista = ctypes.c_void_p()
        _ellenoriz(dll.WlanGetNetworkBssList(kezelo, ctypes.byref(guid), None, _DOT11_BSS_TYPE_ANY,
                                             False, None, ctypes.byref(lista)),
                   "WlanGetNetworkBssList")
        try:
            darab = wintypes.DWORD.from_address(lista.value + 4).value
            tomb = (_WLAN_BSS_ENTRY * darab).from_address(lista.value + _FEJLEC_MERET)
            return [h for h in map(_halozat_bejegyzesbol, tomb) if h is not None]
        finally:
            dll.WlanFreeMemory(lista)


def _halozat_bejegyzesbol(bejegyzes: _WLAN_BSS_ENTRY) -> Halozat | None:
    """Egy C szerkezetből Halozat objektum; ismeretlen frekvenciánál None."""
    csatorna = frekvenciabol_csatorna(round(bejegyzes.ulChCenterFrequency / 1000))
    if csatorna is None:
        return None
    nyers_ssid = bytes(bejegyzes.dot11Ssid.ucSSID[:bejegyzes.dot11Ssid.uSSIDLength])
    return Halozat(
        ssid=nyers_ssid.decode("utf-8", errors="replace"),   # rejtett hálózatnál üres
        bssid=":".join(f"{bajt:02x}" for bajt in bejegyzes.dot11Bssid),
        dbm=float(bejegyzes.lRssi),
        csatorna=csatorna[0],
        sav_ghz=csatorna[1],
    )


def elerheto() -> bool:
    """Igaz, ha a wlanapi.dll betölthető és van wifi-adapter."""
    try:
        with _munkamenet() as (dll, kezelo):
            _aktiv_interfesz(dll, kezelo)
        return True
    except WlanApiHiba:
        return False
