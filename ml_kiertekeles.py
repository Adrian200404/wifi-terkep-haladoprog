"""Gépi tanulásos kiértékelés: a négy jóslómódszer összehasonlítása a két demón.

Futtatás a wifi_terkep_v2 mappából:  python ml_kiertekeles.py
Kiírja az eredménytáblát, és az eredmenyek/ mappába menti:
  ml_eredmenyek.csv, ml_osszehasonlitas.png, ml_josolt_vs_mert.png, ml_tanulasi_gorbe.png
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                  # ablak nélküli rajzolás, csak fájlba
import matplotlib.pyplot as plt

from wifiterkep import demo, ertekeles
from wifiterkep.elemzes import szam

KIMENET = Path(__file__).parent / "eredmenyek"
DEMOK = {"lakas": "Lakás (23 pont)", "oktatasi": "Oktatási szint (46 pont)"}
# A módszerek sorrendje és színe minden ábrán ugyanaz (a legösszetettebbtől).
SORREND = ["tobbfalas", "tavolsag", "idw", "atlag"]
SZINEK = {"tobbfalas": "#2a78d6", "tavolsag": "#eb6834", "idw": "#1baf7a", "atlag": "#eda100"}
ROVID = {"tobbfalas": "Többfalas modell", "tavolsag": "Távolságmodell",
         "idw": "IDW", "atlag": "Átlag (alapmodell)"}
ZAJ_DB = 2.0 / 5 ** 0.5                # a szimulált zaj 2 dB, 5 minta átlaga → kb. 0,9 dB
SZOVEG, HALVANY, HATTER = "#1f2933", "#6b7280", "#fcfcfb"


def abra(szelesseg, magassag, oszlopok=1):
    """Egységes kinézetű üres ábra."""
    fig, tengelyek = plt.subplots(1, oszlopok, figsize=(szelesseg, magassag), facecolor=HATTER)
    for ax in (tengelyek if oszlopok > 1 else [tengelyek]):
        ax.set_facecolor(HATTER)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color("#c9ccd1")
        ax.tick_params(colors=HALVANY)
        ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)
        ax.set_axisbelow(True)
    return fig, tengelyek


def osszehasonlitas_abra(eredmenyek):
    """Oszlopdiagram: RMSE módszerenként, a két demón."""
    fig, ax = abra(9, 4.8)
    szel = 0.19
    for j, modszer in enumerate(SORREND):
        for i, nev in enumerate(DEMOK):
            e = next(r for r in eredmenyek[nev] if r["modszer"] == modszer)
            x = i + (j - 1.5) * (szel + 0.02)
            ax.bar(x, e["rmse"], szel, color=SZINEK[modszer], label=ROVID[modszer] if i == 0 else None)
            ax.text(x, e["rmse"] + 0.25, szam(e["rmse"]), ha="center", color=SZOVEG, fontsize=10)
    ax.axhline(ZAJ_DB, color=HALVANY, linestyle="--", linewidth=1)
    ax.text(1.52, ZAJ_DB + 0.25, f"mérési zaj ≈ {szam(ZAJ_DB)} dB", color=HALVANY, fontsize=9, ha="right")
    ax.set_xticks(range(len(DEMOK)), DEMOK.values(), color=SZOVEG, fontsize=11)
    ax.set_ylabel("RMSE új helyen (dB) – kisebb a jobb", color=SZOVEG)
    ax.set_title("Mennyit téved a módszer egy még nem mért ponton? (leave-one-out)",
                 color=SZOVEG, fontsize=12, loc="left")
    ax.legend(frameon=False, ncols=4, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    fig.tight_layout()
    fig.savefig(KIMENET / "ml_osszehasonlitas.png", dpi=150, facecolor=HATTER)


def josolt_vs_mert_abra(eredmenyek):
    """Szórásdiagram: jósolt és mért jel, IDW és többfalas modell (mindkét demó)."""
    fig, tengelyek = abra(9, 4.6, 2)
    for ax, modszer in zip(tengelyek, ["idw", "tobbfalas"]):
        mert, josolt = [], []
        for nev in DEMOK:
            projekt, _ = demo.demo_projekt(nev)
            e = next(r for r in eredmenyek[nev] if r["modszer"] == modszer)
            mert += [p.dbm for p in projekt.pontok]
            josolt += e["josolt"]
        ax.plot([-100, -30], [-100, -30], color=HALVANY, linestyle="--", linewidth=1)
        ax.scatter(mert, josolt, s=40, color=SZINEK[modszer], edgecolor=HATTER, linewidth=1.5)
        rmse = ertekeles.mutatok(mert, josolt)["rmse"]
        ax.set_title(f"{ROVID[modszer]}: RMSE {szam(rmse)} dB", color=SZOVEG, fontsize=12, loc="left")
        ax.set_xlabel("mért jel (dBm)", color=SZOVEG)
        ax.set_xlim(-100, -30)
        ax.set_ylim(-100, -30)
        ax.set_aspect("equal")
    tengelyek[0].set_ylabel("jósolt jel (dBm)", color=SZOVEG)
    tengelyek[1].text(-98, -36, "a szaggatott vonalon\nhibátlan a jóslat", color=HALVANY, fontsize=9)
    fig.tight_layout()
    fig.savefig(KIMENET / "ml_josolt_vs_mert.png", dpi=150, facecolor=HATTER)


def tanulasi_gorbe_abra(projekt, meretek):
    """Vonaldiagram: a teszthiba a tanítópontok számának függvényében (oktatási szint)."""
    fig, ax = abra(9, 4.8)
    sorok = []
    for modszer in SORREND:
        hibak = ertekeles.tanulasi_gorbe(projekt, meretek, modszer)
        sorok.append([ROVID[modszer]] + [round(h, 2) for h in hibak])
        ax.plot(meretek, hibak, color=SZINEK[modszer], linewidth=2, marker="o", markersize=6,
                label=ROVID[modszer])
        eltolas = -0.45 if modszer == "tobbfalas" else 0   # ne takarja a zajvonal
        ax.text(meretek[-1] + 0.8, hibak[-1] + eltolas, ROVID[modszer], color=SZOVEG, fontsize=9, va="center")
    ax.axhline(ZAJ_DB, color=HALVANY, linestyle="--", linewidth=1)
    ax.set_xlim(0, meretek[-1] + 9)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("tanítópontok száma (a többi pont a teszt)", color=SZOVEG)
    ax.set_ylabel("RMSE a tesztpontokon (dB)", color=SZOVEG)
    ax.set_title("Hány mérés kell? Oktatási szint, méretenként 20 véletlen sorsolás",
                 color=SZOVEG, fontsize=12, loc="left")
    ax.text(22, ZAJ_DB + 0.3, f"mérési zaj ≈ {szam(ZAJ_DB)} dB", color=HALVANY, fontsize=9)
    ax.legend(frameon=False, ncols=4, loc="upper center", bbox_to_anchor=(0.5, -0.14))
    fig.tight_layout()
    fig.savefig(KIMENET / "ml_tanulasi_gorbe.png", dpi=150, facecolor=HATTER)
    return sorok


def main():
    """Kiértékelés, táblázat kiírása, CSV és ábrák mentése."""
    eredmenyek = {}
    with open(KIMENET / "ml_eredmenyek.csv", "w", newline="", encoding="utf-8") as f:
        iro = csv.writer(f, delimiter=";")
        iro.writerow(["demo", "modszer", "rmse_db", "mae_db", "r2", "lefedettseg_eltalalva"])
        for nev, cim in DEMOK.items():
            projekt, _ = demo.demo_projekt(nev)
            eredmenyek[nev] = ertekeles.osszehasonlitas(projekt)
            print(f"\n{cim}\n" + ertekeles.szoveg(eredmenyek[nev]))
            for e in eredmenyek[nev]:
                iro.writerow([nev, e["modszer"], round(e["rmse"], 2), round(e["mae"], 2),
                              round(e["r2"], 3), round(e["pontossag"], 3)])

    osszehasonlitas_abra(eredmenyek)
    josolt_vs_mert_abra(eredmenyek)
    meretek = [4, 6, 8, 10, 15, 20, 30, 40]
    print("\nTanulási görbe (oktatási szint), RMSE dB, tanítópontok:", meretek)
    for sor in tanulasi_gorbe_abra(demo.demo_projekt("oktatasi")[0], meretek):
        print(" ", sor[0], sor[1:])
    print(f"\nAz ábrák és a CSV: {KIMENET}")


if __name__ == "__main__":
    main()
