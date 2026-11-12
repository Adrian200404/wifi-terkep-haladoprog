"""A hőtérkép nézet: módszerválasztó, küszöb, routerek száma, kulcsszámok és térkép."""
from __future__ import annotations

import customtkinter as ctk
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from ..adatok import Projekt
from ..elemzes import Eredmeny
from ..interpolacio import MODSZEREK
from ..statisztika import minosites, szam
from . import rajz

KESLELTETES_MS = 200    # a csúszka húzása közben ennyi nyugalom után számolunk újra


class TerkepNezet(ctk.CTkFrame):
    def __init__(self, szulo, app):
        super().__init__(szulo, fg_color=rajz.HATTER)
        self.app = app
        self.projekt: Projekt | None = None
        self.eredmeny: Eredmeny | None = None
        self.ax = None
        self._idozito = None
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._eszkozsor()
        self._kulcsszamok()

        self.abra = Figure(facecolor=rajz.HATTER)
        self.vaszon = FigureCanvasTkAgg(self.abra, master=self)
        self.vaszon.get_tk_widget().configure(bg=rajz.HATTER, highlightthickness=0)
        self.vaszon.get_tk_widget().grid(row=2, column=0, sticky="nsew", padx=16)
        self.vaszon.mpl_connect("motion_notify_event", self._mozgas)

        self.info = ctk.CTkLabel(self, anchor="w", justify="left", text_color=rajz.SZOVEG_HALVANY,
                                 height=30, wraplength=960)
        self.info.grid(row=3, column=0, sticky="ew", padx=20, pady=(4, 10))

    def _eszkozsor(self) -> None:
        sor = ctk.CTkFrame(self, fg_color="transparent")
        sor.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))

        self.modszer_nevek = {nev: kulcs for kulcs, nev in MODSZEREK.items()}
        self.modszer = ctk.CTkSegmentedButton(sor, values=list(self.modszer_nevek), command=self._modszer_valtas)
        self.modszer.set(MODSZEREK[self.app.modszer])
        self.modszer.pack(side="left")

        self.kuszob_felirat = ctk.CTkLabel(sor, width=120, anchor="e", text_color=rajz.SZOVEG_HALVANY,
                                           text=f"Küszöb: {self.app.kuszob_dbm:.0f} dBm")
        self.kuszob_felirat.pack(side="left", padx=(18, 6))
        self.kuszob = ctk.CTkSlider(sor, from_=-85, to=-50, number_of_steps=35, width=170,
                                    command=self._kuszob_huzas)
        self.kuszob.set(self.app.kuszob_dbm)
        self.kuszob.pack(side="left")

        ctk.CTkLabel(sor, text="Routerek:", text_color=rajz.SZOVEG_HALVANY).pack(side="left", padx=(18, 6))
        self.router_db = ctk.CTkSegmentedButton(sor, values=["1", "2", "3"], command=self._router_db_valtas)
        self.router_db.set(str(self.app.router_db))
        self.router_db.pack(side="left")

    def _kulcsszamok(self) -> None:
        """Négy kulcsszám a térkép fölött: a lényeg olvasható diagram nélkül is."""
        keret = ctk.CTkFrame(self, fg_color="transparent")
        keret.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 6))
        self.kartyak: dict[str, ctk.CTkLabel] = {}
        for oszlop, nev in enumerate(("Lefedettség", "Átlagjel", "Gyenge zónák", "Javasolt helyekkel")):
            keret.grid_columnconfigure(oszlop, weight=1, uniform="kartya")
            kartya = ctk.CTkFrame(keret, fg_color=rajz.PANEL, corner_radius=8)
            kartya.grid(row=0, column=oszlop, sticky="ew", padx=(0 if oszlop == 0 else 8, 0))
            ctk.CTkLabel(kartya, text=nev, text_color=rajz.SZOVEG_TOMPA, height=18,
                         font=ctk.CTkFont(size=12)).pack(anchor="w", padx=12, pady=(7, 0))
            ertek = ctk.CTkLabel(kartya, text="–", text_color=rajz.SZOVEG, height=30,
                                 font=ctk.CTkFont(size=20, weight="bold"))
            ertek.pack(anchor="w", padx=12, pady=(0, 7))
            self.kartyak[nev] = ertek

    # --- Beállítások ---

    def _modszer_valtas(self, nev: str) -> None:
        self.app.modszer = self.modszer_nevek[nev]
        self.app.elemzes_frissitese(terv_is=False)      # a routerjavaslat nem függ a módszertől

    def _kuszob_huzas(self, ertek: float) -> None:
        self.kuszob_felirat.configure(text=f"Küszöb: {ertek:.0f} dBm")
        if self._idozito is not None:
            self.after_cancel(self._idozito)
        self._idozito = self.after(KESLELTETES_MS, lambda: self.app.kuszob_beallitasa(round(ertek)))

    def _router_db_valtas(self, ertek: str) -> None:
        self.app.router_db = int(ertek)
        self.app.elemzes_frissitese()

    # --- Rajzolás ---

    def frissites(self, projekt: Projekt, eredmeny: Eredmeny | None, terv_fut: bool = False) -> None:
        self.projekt, self.eredmeny = projekt, eredmeny
        self.abra.clear()
        self.ax = None
        if eredmeny is None:
            for ertek in self.kartyak.values():
                ertek.configure(text="–")
            self.info.configure(text="A hőtérképhez legalább egy mérés kell: mérj az Alaprajz és mérés oldalon.")
            self.vaszon.draw_idle()
            return
        self._kartyak_kitoltese(eredmeny, terv_fut)
        self._terkep_rajzolasa(projekt, eredmeny)
        self.alap_info()

    def _kartyak_kitoltese(self, e: Eredmeny, terv_fut: bool) -> None:
        atlag = e.jel_osszegzes["atlag"]
        terulet = sum(z.terulet_m2 for z in e.zonak)
        self.kartyak["Lefedettség"].configure(text=f"{e.lefedettseg:.0%}")
        self.kartyak["Átlagjel"].configure(text=f"{atlag:.0f} dBm, {minosites(atlag).lower()}")
        self.kartyak["Gyenge zónák"].configure(text=f"{len(e.zonak)} db, {terulet:.0f} m²" if e.zonak else "nincs")
        if e.terv:
            self.kartyak["Javasolt helyekkel"].configure(text=f"{e.terv.lefedettseg[-1]:.0%}")
        else:
            szoveg = "számítás…" if terv_fut else "nincs modell" if e.modell is None else "–"
            self.kartyak["Javasolt helyekkel"].configure(text=szoveg)

    def _terkep_rajzolasa(self, projekt: Projekt, e: Eredmeny) -> None:
        ax = self.ax = self.abra.add_subplot()
        rajz.tengely_elokeszitese(ax, projekt.alaprajz)
        kep = ax.imshow(e.terkep, extent=e.racs.kiterjedes(), cmap=rajz.JEL_SZINSKALA,
                        norm=rajz.jel_norma(e.kuszob_dbm), interpolation="bilinear", zorder=1)
        # A küszöb vonala színek nélkül is megmutatja a gyenge terület határát.
        if np.nanmin(e.terkep) < e.kuszob_dbm < np.nanmax(e.terkep):
            ax.contour(e.racs.x, e.racs.y, e.terkep, levels=[e.kuszob_dbm], colors=rajz.SZOVEG,
                       linewidths=1.0, linestyles="--", zorder=2)
        rajz.alaprajz_rajzolasa(ax, projekt.alaprajz, kitoltes=False)
        rajz.pontok_rajzolasa(ax, projekt.pontok, e.kuszob_dbm, meret=26)
        if e.modell:
            felirat = "Router (becsült)" if e.router_becsult else "Router"
            rajz.router_rajzolasa(ax, *e.modell.router, felirat)
        elif projekt.router:
            rajz.router_rajzolasa(ax, *projekt.router)
        if e.terv:
            for i, (x, y) in enumerate(e.terv.routerek, start=1):
                felirat = "Javasolt hely" if len(e.terv.routerek) == 1 else f"Javasolt hely {i}"
                rajz.router_rajzolasa(ax, x, y, felirat, javaslat=True)
        rajz.szinskala_rajzolasa(self.abra, ax, kep, e.kuszob_dbm)
        self.abra.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.08)
        self.vaszon.draw_idle()

    def alap_info(self) -> None:
        e = self.eredmeny
        if e is None:
            return
        reszek = []
        if e.modell:
            reszek.append(f"Modell: n = {szam(e.modell.n, 2)}, L = {szam(e.modell.l_db)} dB/fal, "
                          f"hiba ±{szam(e.modell.rmse_db)} dB.")
        reszek += e.figyelmeztetesek
        self.info.configure(text=" ".join(reszek) or "Vidd az egeret a térkép fölé a becsült jelhez.")

    def _mozgas(self, esemeny) -> None:
        """A kurzor alatti cella becsült jele; a NaN (épületen kívül) nem jelenik meg."""
        e = self.eredmeny
        if e is None or self.ax is None or esemeny.inaxes is not self.ax:
            return
        oszlop = int((esemeny.xdata - e.racs.x[0]) / e.racs.lepes + 0.5)
        sor = int((esemeny.ydata - e.racs.y[0]) / e.racs.lepes + 0.5)
        if not (0 <= sor < e.racs.alak[0] and 0 <= oszlop < e.racs.alak[1]) or np.isnan(e.terkep[sor, oszlop]):
            self.alap_info()
            return
        dbm = float(e.terkep[sor, oszlop])
        szoba = self.projekt.alaprajz.szoba_neve(esemeny.xdata, esemeny.ydata) or "falon kívül"
        self.info.configure(text=f"{szoba}: becsült jel {dbm:.0f} dBm ({minosites(dbm)})")
