"""Minden számítás egy helyen: a felület csak ezt hívja.

Az elemzes() egy projektből kiszámol mindent (hőtérkép, modell, lefedettség,
gyenge szobák, csatornák), és egy szótárban adja vissza.
"""
import statistics
from collections import Counter

from . import csatorna, modell, terkep

KUSZOB_DBM = -67.0       # videóhíváshoz ajánlott minimum
ROSSZ_ILLESZKEDES = 6.0  # dB; ennél nagyobb hibánál figyelmeztetünk


def sajat_halozat(projekt):
    """A saját hálózat neve: amelyiken a legtöbb mérés készült."""
    nevek = [p.ssid for p in projekt.pontok if p.ssid]
    return Counter(nevek).most_common(1)[0][0] if nevek else ""


def modell_betanitasa(projekt):
    """A terjedési modell betanítása. Visszaad: (modell vagy None, üzenet)."""
    pontok, alaprajz = projekt.pontok, projekt.alaprajz
    try:
        if projekt.router:
            uj = modell.illesztes(alaprajz, pontok, projekt.router)
        else:
            uj = modell.router_becslese(alaprajz, pontok)
    except ValueError as hiba:
        return None, str(hiba)
    if uj.hiba > ROSSZ_ILLESZKEDES:
        return uj, (f"A modell gyengén illeszkedik (±{szam(uj.hiba)} dB): "
                    "lehet, hogy rossz helyen van bejelölve a router.")
    return uj, ""


def elemzes(projekt, modszer="modell", kuszob_dbm=KUSZOB_DBM):
    """Mindent kiszámol. A modszer: "idw" vagy "modell"."""
    e = {"kuszob": kuszob_dbm, "uzenet": ""}
    e["modell"], e["uzenet"] = modell_betanitasa(projekt)

    # Hőtérkép a választott módszerrel (ha nincs modell, IDW).
    X, Y = terkep.racs(projekt.alaprajz)
    if modszer == "modell" and e["modell"] is not None:
        becsles = e["modell"].jel(X, Y)
        e["modszer"] = "modell"
    else:
        becsles = terkep.idw(projekt.pontok, X, Y)
        e["modszer"] = "idw"
    e["X"], e["Y"] = X, Y
    e["terkep"] = terkep.epuleten_kivul_ures(projekt.alaprajz, X, Y, becsles)

    # Kulcsszámok.
    e["lefedettseg"] = terkep.lefedettseg(e["terkep"], kuszob_dbm)
    e["atlag"] = statistics.mean(p.dbm for p in projekt.pontok)
    szobak = terkep.szobak_atlaga(projekt.alaprajz, X, Y, e["terkep"])
    e["gyenge_szobak"] = [(nev, jel) for nev, jel in szobak if jel < kuszob_dbm]

    # Csatornák mindkét sávon.
    sajat = sajat_halozat(projekt)
    e["zavar"], e["ajanlas"] = {}, {}
    for sav in (2.4, 5.0):
        if any(h.sav_ghz == sav for h in projekt.halozatok):
            e["zavar"][sav] = csatorna.zavar_csatornankent(projekt.halozatok, sav, sajat)
            e["ajanlas"][sav] = csatorna.ajanlott_csatorna(e["zavar"][sav], sav)
    return e


def proba_router(projekt, e, hely):
    """„Mi lenne, ha ide tenném?” A betanított modell (A, n, L) egy másik routerhellyel.

    Az épület tulajdonságait (n, L) a mérésekből tanultuk meg, ezért bármely
    routerhelyre kiszámolható a várható jel. Visszaad: (hőtérkép, lefedettség).
    """
    m = e["modell"]
    proba = modell.Modell(hely, m.a, m.n, m.l, 0.0, projekt.alaprajz)
    becsles = terkep.epuleten_kivul_ures(projekt.alaprajz, e["X"], e["Y"], proba.jel(e["X"], e["Y"]))
    return becsles, terkep.lefedettseg(becsles, e["kuszob"])


def szam(ertek, tizedes=1):
    """Szám magyar írásmóddal, tizedesvesszővel: szam(-63.25) → "-63,2"."""
    return f"{ertek:.{tizedes}f}".replace(".", ",")


def riport(projekt, e, javaslat=None):
    """Az eredmény szövegesen, a Riport fülhöz és a TXT-mentéshez."""
    modszer = "fizikai modell" if e["modszer"] == "modell" else "IDW"
    sorok = [
        f"Wi-Fi lefedettségi riport: {projekt.alaprajz.nev}",
        "",
        f"Mérési pontok: {len(projekt.pontok)} db, átlagos jel: {szam(e['atlag'])} dBm",
        f"Hőtérkép módszere: {modszer}",
        f"Lefedettség ({szam(e['kuszob'], 0)} dBm felett): {e['lefedettseg']:.0%}",
    ]
    m = e["modell"]
    if m is not None:
        sorok.append(f"Modell: A = {szam(m.a)} dBm, n = {szam(m.n, 2)}, L = {szam(m.l)} dB/fal, "
                     f"hiba ±{szam(m.hiba)} dB, router: ({szam(m.router[0])}; {szam(m.router[1])}) m")
    if e["gyenge_szobak"]:
        nevek = ", ".join(f"{nev} ({szam(jel, 0)} dBm)" for nev, jel in e["gyenge_szobak"])
        sorok.append(f"Gyenge szobák: {nevek}")
    if javaslat:
        hely = javaslat["hely"]
        sorok.append(f"Javasolt routerhely: ({szam(hely[0])}; {szam(hely[1])}) m, "
                     f"várható lefedettség: {javaslat['lefedettseg']:.0%}")
    for sav, cs in e["ajanlas"].items():
        sorok.append(f"Ajánlott csatorna ({szam(sav, 1).replace(',0', '')} GHz): {cs}")
    if e["uzenet"]:
        sorok += ["", "Megjegyzés: " + e["uzenet"]]
    return "\n".join(sorok)
