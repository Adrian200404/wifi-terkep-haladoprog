"""A felület közös színei és a nézetek közös rajzoló függvényei.

A jelerősség színskálája kétpólusú: a semleges közép a küszöbérték, felette kék
(jó), alatta piros (gyenge). Így a kép egyből megmutatja a lényeget, vagyis hogy
hol van a jel a küszöb alatt. A szivárványos vagy piros–zöld skála helyett azért
ezt használjuk, mert színtévesztéssel is olvasható, és nem sugall hamis határokat.
"""
from __future__ import annotations

from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

from ..adatok import MeresiPont
from ..alaprajz import Alaprajz

# Felületek és szövegek
HATTER = "#1a1a19"
PANEL = "#232322"
PANEL_VILAGOS = "#2e2e2c"
SZOVEG = "#f0efec"
SZOVEG_HALVANY = "#c3c2b7"
SZOVEG_TOMPA = "#8f8e85"
KIEMELES = "#3987e5"
KIEMELES_SOTET = "#2a78d6"
HIBA = "#ec835a"

BETU = "Segoe UI"

# A skála szélei: -35 dBm-nél erősebb és -95 dBm-nél gyengébb jel gyakorlatilag nem számít.
JEL_MIN_DBM = -95.0
JEL_MAX_DBM = -35.0
JEL_SZINSKALA = LinearSegmentedColormap.from_list(
    "jel", ["#d03b3b", "#ec835a", "#383835", "#3987e5", "#a5cdf7"])


def jel_norma(kuszob_dbm: float) -> TwoSlopeNorm:
    """A dBm értékeket 0–1 közé képezi úgy, hogy a küszöb pont a skála közepére essen."""
    kozep = min(max(kuszob_dbm, JEL_MIN_DBM + 1), JEL_MAX_DBM - 1)
    return TwoSlopeNorm(vmin=JEL_MIN_DBM, vcenter=kozep, vmax=JEL_MAX_DBM)


def tengely_elokeszitese(ax, alaprajz: Alaprajz) -> None:
    """Méretarányos tengely, a kép tetején y = 0 (mint az alaprajz koordinátái)."""
    ax.set_facecolor(HATTER)
    ax.set_aspect("equal")
    ax.set_xlim(-0.3, alaprajz.szelesseg_m + 0.3)
    ax.set_ylim(alaprajz.magassag_m + 0.3, -0.3)
    ax.axis("off")


def alaprajz_rajzolasa(ax, alaprajz: Alaprajz, kitoltes: bool = True) -> None:
    """Szobák, falak és szobanevek. A nevek a szoba bal felső sarkába kerülnek,
    hogy a mérési pontok ne takarják őket. Hőtérkép fölé kitöltés nélkül rajzoljuk."""
    if kitoltes:
        for s in alaprajz.szobak:
            ax.fill([s.x, s.x + s.szelesseg, s.x + s.szelesseg, s.x],
                    [s.y, s.y, s.y + s.magassag, s.y + s.magassag], color=PANEL, zorder=1)
    for f in alaprajz.falak:
        ax.plot([f.x1, f.x2], [f.y1, f.y2], color=SZOVEG_HALVANY, linewidth=1.3,
                solid_capstyle="round", zorder=3)
    # A hőtérkép színes hátterén a név csak sötét alátéttel olvasható.
    alatet = None if kitoltes else {"facecolor": HATTER, "edgecolor": "none", "alpha": 0.7, "pad": 1.5}
    for s in alaprajz.szobak:
        ax.annotate(s.nev, (s.x, s.y), xytext=(5, -5), textcoords="offset points",
                    ha="left", va="top", color=SZOVEG, fontsize=8, fontfamily=BETU,
                    annotation_clip=True, zorder=6, bbox=alatet)


def pontok_rajzolasa(ax, pontok: list[MeresiPont], kuszob_dbm: float, meret: float = 64):
    """Mérési pontok a jelerősség színével. A világos gyűrű miatt a küszöb körüli
    pontok is látszanak, pedig a színük közel áll a sötét háttérhez."""
    if not pontok:
        return None
    return ax.scatter([p.x for p in pontok], [p.y for p in pontok], c=[p.dbm for p in pontok],
                      cmap=JEL_SZINSKALA, norm=jel_norma(kuszob_dbm), s=meret,
                      edgecolors=SZOVEG_HALVANY, linewidths=0.8, zorder=4)


def router_rajzolasa(ax, x: float, y: float, felirat: str = "Router", javaslat: bool = False) -> None:
    """A router jelölése alakkal és felirattal, hogy ne csak a szín azonosítsa.
    A jelenlegi router négyzet, a javasolt hely rombusz."""
    ax.scatter([x], [y], marker="D" if javaslat else "s", s=80, color=KIEMELES if javaslat else SZOVEG,
               edgecolors=SZOVEG if javaslat else HATTER, linewidths=1.5, zorder=5)
    ax.annotate(felirat, (x, y), xytext=(8, 0), textcoords="offset points", va="center",
                color=SZOVEG, fontsize=9, fontweight="bold", fontfamily=BETU, zorder=6,
                bbox={"facecolor": HATTER, "edgecolor": "none", "alpha": 0.75, "pad": 1.5})


def szinskala_rajzolasa(abra, ax, mappable, kuszob_dbm: float) -> None:
    """Vízszintes skála a kép alatt, a küszöb jelölésével."""
    skala = abra.colorbar(mappable, ax=ax, orientation="horizontal", fraction=0.035, pad=0.02,
                          aspect=40, shrink=0.6)
    skala.outline.set_visible(False)
    skala.ax.tick_params(colors=SZOVEG_HALVANY, labelsize=8, length=0)
    skala.set_ticks([JEL_MIN_DBM, kuszob_dbm, JEL_MAX_DBM])
    skala.set_ticklabels([f"{JEL_MIN_DBM:.0f} dBm", f"küszöb: {kuszob_dbm:.0f} dBm", f"{JEL_MAX_DBM:.0f} dBm"],
                         fontfamily=BETU)
