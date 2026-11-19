"""Gépi tanulás: a jóslómódszerek kiértékelése és összehasonlítása.

A kérdés: egy még nem mért helyen milyen pontosan jósolja meg a módszer a jelet?
Ezt csak olyan pontokon lehet becsületesen megmérni, amelyeken a módszer NEM
tanult. Ezért keresztvalidációt használunk (leave-one-out): minden mérési pontot
egyszer kihagyunk, a többin tanítunk, és a kihagyott pontot jósoljuk meg.

Négy módszert hasonlítunk össze, a legegyszerűbbtől a legösszetettebbig:
- átlag: mindenhova a mérések átlagát mondja (alapmodell, ezt kell megverni);
- IDW: a közeli mérések súlyozott átlaga (nem tanul paramétert);
- távolságmodell: jel = A − 10·n·log10(d), falak nélkül (2 paraméter);
- többfalas modell: jel = A − 10·n·log10(d) − L·k (3 paraméter, a program modellje).
"""
import math
import random
import statistics

import numpy as np
from scipy.optimize import lsq_linear

from . import modell, terkep
from .elemzes import KUSZOB_DBM, szam

MODSZEREK = {
    "atlag": "Átlag (alapmodell)",
    "idw": "IDW (interpoláció)",
    "tavolsag": "Távolságmodell (falak nélkül)",
    "tobbfalas": "Többfalas modell (Motley–Keenan)",
}


def tavolsag(p, router):
    """A pont távolsága a routertől (legalább MIN_TAVOLSAG, a log10(0) miatt)."""
    return max(math.hypot(p.x - router[0], p.y - router[1]), modell.MIN_TAVOLSAG)


def tavolsag_modell(pontok, router):
    """Lineáris regresszió falak nélkül: jel = A − 10·n·log10(d). Visszaad: (A, n)."""
    X = np.array([[1.0, -10 * math.log10(tavolsag(p, router))] for p in pontok])
    y = np.array([p.dbm for p in pontok])
    return lsq_linear(X, y, bounds=(modell.ALSO_KORLAT[:2], modell.FELSO_KORLAT[:2])).x


def josol(modszer, tanito, teszt, alaprajz, router):
    """A tanító pontokon tanít, és a teszt pontokra jósol. Visszaad: dBm-lista."""
    if modszer == "atlag":
        atlag = statistics.mean(p.dbm for p in tanito)
        return [atlag] * len(teszt)
    if modszer == "idw":
        # Az idw() rácsra számol; egy pont egy 1×1-es „rács”.
        return [float(terkep.idw(tanito, np.array([[p.x]]), np.array([[p.y]]))[0, 0]) for p in teszt]
    if modszer == "tavolsag":
        a, n = tavolsag_modell(tanito, router)
        return [a - 10 * n * math.log10(tavolsag(p, router)) for p in teszt]
    # "tobbfalas": a program saját modellje (modell.py)
    m = modell.illesztes(alaprajz, tanito, router)
    return [float(m.jel(p.x, p.y)) for p in teszt]


def routerhely(projekt):
    """A router helye: a megadott, vagy ha nincs, az összes mérésből becsülve."""
    if projekt.router:
        return projekt.router
    return modell.router_becslese(projekt.alaprajz, projekt.pontok).router


def kihagyasos_josolas(projekt, modszer):
    """Leave-one-out keresztvalidáció: minden pont jóslata úgy, hogy azon nem tanultunk."""
    router = routerhely(projekt)
    pontok = projekt.pontok
    josolt = []
    for i, p in enumerate(pontok):
        tanito = pontok[:i] + pontok[i + 1:]       # mindenki, kivéve az i-ediket
        josolt += josol(modszer, tanito, [p], projekt.alaprajz, router)
    return josolt


def mutatok(mert, josolt, kuszob_dbm=KUSZOB_DBM):
    """Teljesítménymutatók: RMSE, MAE (dB), R², és a lefedettség eltalálásának aránya."""
    mert, josolt = np.array(mert), np.array(josolt)
    hiba = josolt - mert
    return {
        "rmse": float(np.sqrt(np.mean(hiba ** 2))),            # nagy hibákat jobban bünteti
        "mae": float(np.mean(np.abs(hiba))),                     # átlagos abszolút hiba
        "r2": float(1 - np.sum(hiba ** 2) / np.sum((mert - mert.mean()) ** 2)),
        "pontossag": float(np.mean((josolt >= kuszob_dbm) == (mert >= kuszob_dbm))),
    }


def osszehasonlitas(projekt, kuszob_dbm=KUSZOB_DBM):
    """Mind a négy módszer kiértékelése keresztvalidációval. Visszaad: szótárak listája."""
    mert = [p.dbm for p in projekt.pontok]
    eredmeny = []
    for modszer, nev in MODSZEREK.items():
        josolt = kihagyasos_josolas(projekt, modszer)
        eredmeny.append({"modszer": modszer, "nev": nev, "josolt": josolt,
                         **mutatok(mert, josolt, kuszob_dbm)})
    return eredmeny


def tanulasi_gorbe(projekt, meretek, modszer="tobbfalas", ismetles=20, mag=1):
    """Hány mérés kell? Véletlen tanítóhalmazok adott mérettel, a többi ponton teszt.

    Méretenként `ismetles`-szer sorsol, és a teszthibák (RMSE) átlagát adja vissza.
    """
    router = routerhely(projekt)
    pontok = projekt.pontok
    veletlen = random.Random(mag)
    eredmeny = []
    for meret in meretek:
        hibak = []
        for _ in range(ismetles):
            sorszamok = set(veletlen.sample(range(len(pontok)), meret))
            tanito = [p for i, p in enumerate(pontok) if i in sorszamok]
            teszt = [p for i, p in enumerate(pontok) if i not in sorszamok]
            josolt = josol(modszer, tanito, teszt, projekt.alaprajz, router)
            hibak.append(mutatok([p.dbm for p in teszt], josolt)["rmse"])
        eredmeny.append(statistics.mean(hibak))
    return eredmeny


def szoveg(eredmenyek):
    """Az összehasonlítás szövegesen, a Riport fülhöz."""
    sorok = ["Modellek összehasonlítása (leave-one-out keresztvalidáció):"]
    for e in eredmenyek:
        sorok.append(f"- {e['nev']}: RMSE {szam(e['rmse'])} dB, MAE {szam(e['mae'])} dB, "
                     f"R² {szam(e['r2'], 2)}, lefedettség eltalálva: {e['pontossag']:.0%}")
    legjobb = min(eredmenyek, key=lambda e: e["rmse"])
    sorok.append(f"A legjobb: {legjobb['nev']}, új helyen átlagosan ±{szam(legjobb['rmse'])} dB hibával.")
    return "\n".join(sorok)
