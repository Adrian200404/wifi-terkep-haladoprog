"""A felület színei és rajzoló függvényei (matplotlib).

A jelerősség színskálája: piros (gyenge) → sötétszürke (a küszöb) → kék (erős).
A piros–zöld skálát kerüljük, mert színtévesztéssel nem olvasható.
"""
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.patches import Arc, Rectangle

HATTER = "#1a1a19"
SZOBA = "#262624"
FAL = "#c3c2b7"
SZOVEG = "#f0efec"
HALVANY = "#9a998f"
KIEMELES = "#3987e5"
ABLAK = "#8fc1ea"

SZINSKALA = LinearSegmentedColormap.from_list("jel", ["#d03b3b", "#ec835a", "#383835", "#3987e5", "#a5cdf7"])
JEL_MIN, JEL_MAX = -95.0, -35.0


def norma(kuszob):
    """A dBm értékeket színekhez rendeli úgy, hogy a küszöb a skála közepére essen."""
    return TwoSlopeNorm(vmin=JEL_MIN, vcenter=kuszob, vmax=JEL_MAX)


def uj_rajz(ax, alaprajz):
    """Üres, méretarányos rajzlap az alaprajzhoz (y lefelé nő, mint a képeken)."""
    ax.clear()
    ax.set_facecolor(HATTER)
    ax.set_aspect("equal")
    ax.set_xlim(-0.3, alaprajz.szelesseg_m + 0.3)
    ax.set_ylim(alaprajz.magassag_m + 0.3, -0.3)
    ax.axis("off")


def alaprajz_rajzolasa(ax, alaprajz, kitoltve=True):
    """Tervrajzszerű alaprajz: szobák, falak, ajtók nyitásívvel, ablakok,
    a szoba neve és területe a bal felső sarokban."""
    if kitoltve:
        for s in alaprajz.szobak:
            ax.add_patch(Rectangle((s.x, s.y), s.szelesseg, s.magassag, color=SZOBA, zorder=1))
    for (x1, y1), (x2, y2) in alaprajz.falak:
        ax.plot([x1, x2], [y1, y2], color=FAL, linewidth=2.4, solid_capstyle="projecting", zorder=3)
    for ablak in alaprajz.ablakok:
        (x1, y1), (x2, y2) = ablak.vegpontok()
        ax.plot([x1, x2], [y1, y2], color=ABLAK, linewidth=4, solid_capstyle="butt", zorder=4)
        ax.plot([x1, x2], [y1, y2], color=HATTER, linewidth=1, zorder=4)
    for ajto in alaprajz.ajtok:
        ajto_rajzolasa(ax, alaprajz, ajto)
    alatet = None if kitoltve else {"facecolor": HATTER, "edgecolor": "none", "alpha": 0.7}
    for s in alaprajz.szobak:
        terulet = f"{s.szelesseg * s.magassag:.1f} m²".replace(".", ",")
        ax.annotate(f"{s.nev}\n{terulet}", (s.x, s.y), xytext=(6, -6), textcoords="offset points",
                    va="top", color=SZOVEG, fontsize=8, linespacing=1.3, zorder=6, bbox=alatet)


def ajto_rajzolasa(ax, alaprajz, ajto):
    """Ajtó, ahogy a tervrajzokon szokás: az ajtólap és egy negyedkör a nyitás irányában.

    Ha az alaprajzfájl megadja ("nyilik"), arra nyílik; különben abba a szobába,
    amelyik a fal „lefelé” vagy „jobbra” eső oldalán van, és ha ott nincs szoba
    (külső ajtó), akkor a másik oldalra.
    """
    w = ajto.szelesseg
    if ajto.fal == "vizszintes":
        zsaner = (ajto.x - w / 2, ajto.y)                     # a bal végén van a zsaner
        if ajto.nyilik:
            irany = 1 if ajto.nyilik == "le" else -1
        else:
            irany = 1 if alaprajz.szoba_neve(ajto.x, ajto.y + 0.3) else -1
        lap_vege = (zsaner[0], ajto.y + irany * w)
        szogek = (0, 90) if irany == 1 else (270, 360)
    else:
        zsaner = (ajto.x, ajto.y - w / 2)                     # a felső végén van a zsaner
        if ajto.nyilik:
            irany = 1 if ajto.nyilik == "jobbra" else -1
        else:
            irany = 1 if alaprajz.szoba_neve(ajto.x + 0.3, ajto.y) else -1
        lap_vege = (ajto.x + irany * w, zsaner[1])
        szogek = (0, 90) if irany == 1 else (90, 180)
    ax.plot([zsaner[0], lap_vege[0]], [zsaner[1], lap_vege[1]], color=FAL, linewidth=1.2, zorder=4)
    ax.add_patch(Arc(zsaner, 2 * w, 2 * w, theta1=szogek[0], theta2=szogek[1],
                     color=FAL, linewidth=0.8, linestyle="--", zorder=4))


def pontok_rajzolasa(ax, pontok, kuszob, meret=60):
    """A mérési pontok a jelerősség színével, világos szegéllyel."""
    if not pontok:
        return None
    return ax.scatter([p.x for p in pontok], [p.y for p in pontok], c=[p.dbm for p in pontok],
                      cmap=SZINSKALA, norm=norma(kuszob), s=meret,
                      edgecolors=FAL, linewidths=0.8, zorder=4)


def router_rajzolasa(ax, hely, felirat, javaslat=False):
    """A router (négyzet, felirat jobbra) vagy a javasolt hely (kék rombusz, felirat alatta)."""
    ax.scatter([hely[0]], [hely[1]], marker="D" if javaslat else "s", s=80,
               color=KIEMELES if javaslat else SZOVEG, edgecolors=SZOVEG, zorder=5)
    eltolas, igazitas = ((0, -12), "center") if javaslat else ((8, 0), "left")
    ax.annotate(felirat, hely, xytext=eltolas, textcoords="offset points", va="center", ha=igazitas,
                color=SZOVEG, fontsize=9, fontweight="bold", zorder=6,
                bbox={"facecolor": HATTER, "edgecolor": "none", "alpha": 0.75})


def proba_rajzolasa(ax, hely):
    """A próba-router: sárga csillag, „Próba-router” felirattal alatta."""
    ax.scatter([hely[0]], [hely[1]], marker="*", s=260, color="#f5c542", edgecolors=HATTER, linewidths=1, zorder=7)
    ax.annotate("Próba-router", hely, xytext=(0, -14), textcoords="offset points", va="center", ha="center",
                color=SZOVEG, fontsize=9, fontweight="bold", zorder=7,
                bbox={"facecolor": HATTER, "edgecolor": "none", "alpha": 0.75})


def szinskala_rajzolasa(abra, ax, kep, kuszob):
    """Vízszintes színskála a rajz alatt, a küszöb jelölésével."""
    skala = abra.colorbar(kep, ax=ax, orientation="horizontal", fraction=0.035, pad=0.02, shrink=0.6)
    skala.outline.set_visible(False)
    skala.ax.tick_params(colors=HALVANY, labelsize=8, length=0)
    skala.set_ticks([JEL_MIN, kuszob, JEL_MAX])
    skala.set_ticklabels([f"{JEL_MIN:.0f} dBm", f"küszöb: {kuszob:.0f} dBm", f"{JEL_MAX:.0f} dBm"])
