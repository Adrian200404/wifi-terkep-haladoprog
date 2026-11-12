"""Az alaprajz nézet: itt lehet mérni (kattintással) és bejelölni a routert."""
from __future__ import annotations

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from ..adatok import Projekt
from ..statisztika import minosites, szam
from . import rajz

MOD_MERES = "Mérés"
MOD_ROUTER = "Router bejelölése"
FOGASI_TAV_M = 0.6      # ennyire közel kell lenni egy ponthoz, hogy megjelenjenek az adatai


class AlaprajzNezet(ctk.CTkFrame):
    """Eszközsor, alaprajz (matplotlib) és egy információs sor."""

    def __init__(self, szulo, app):
        super().__init__(szulo, fg_color=rajz.HATTER)
        self.app = app
        self.projekt: Projekt | None = None
        self.kuszob_dbm = -67.0
        self.fuggo_pont: tuple[float, float] | None = None
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._eszkozsor()

        self.abra = Figure(facecolor=rajz.HATTER)
        self.vaszon = FigureCanvasTkAgg(self.abra, master=self)
        self.vaszon.get_tk_widget().configure(bg=rajz.HATTER, highlightthickness=0)
        self.vaszon.get_tk_widget().grid(row=1, column=0, sticky="nsew", padx=16)
        self.vaszon.mpl_connect("button_press_event", self._kattintas)
        self.vaszon.mpl_connect("motion_notify_event", self._mozgas)

        self.info = ctk.CTkLabel(self, anchor="w", text_color=rajz.SZOVEG_HALVANY, height=30)
        self.info.grid(row=2, column=0, sticky="ew", padx=20, pady=(4, 10))
        self.alap_info()

    def _eszkozsor(self) -> None:
        sor = ctk.CTkFrame(self, fg_color="transparent")
        sor.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))

        self.mod = ctk.CTkSegmentedButton(sor, values=[MOD_MERES, MOD_ROUTER],
                                          command=lambda _: self.alap_info())
        self.mod.set(MOD_MERES)
        self.mod.pack(side="left")

        ctk.CTkLabel(sor, text="Mérő:", text_color=rajz.SZOVEG_HALVANY).pack(side="left", padx=(20, 6))
        self.mero_valaszto = ctk.CTkSegmentedButton(sor, values=["Szimulált", "Valódi"],
                                                    command=lambda _: self.alap_info())
        self.mero_valaszto.set("Szimulált")
        self.mero_valaszto.pack(side="left")

        self.torles = ctk.CTkButton(sor, text="Utolsó pont törlése", width=140, fg_color=rajz.PANEL_VILAGOS,
                                    hover_color=rajz.KIEMELES_SOTET, command=self.app.utolso_pont_torlese)
        self.torles.pack(side="left", padx=(20, 0))

        # A mérés alatt megjelenő elemek
        self.leallito = ctk.CTkButton(sor, text="Leállítás", width=90, fg_color=rajz.PANEL_VILAGOS,
                                      hover_color=rajz.KIEMELES_SOTET, command=self.app.meres_leallitasa)
        self.folyamat = ctk.CTkProgressBar(sor, width=160, progress_color=rajz.KIEMELES)

    def alap_info(self) -> None:
        if self.mod.get() == MOD_ROUTER:
            self.info.configure(text="Kattints oda, ahol a router van. A hely ismeretében pontosabb a modell.")
        elif self.mero_valaszto.get() == "Valódi":
            self.info.configure(text="Vidd a gépet a mérendő helyre, és kattints rá az alaprajzon. "
                                     "Egy mérés kb. 5 másodperc.")
        else:
            self.info.configure(text="Kattints az alaprajzra egy szimulált méréshez. "
                                     "Egy pont adataihoz vidd fölé az egeret.")

    def meres_allapot(self, fut: bool) -> None:
        """A mérés alatt folyamatjelző és Leállítás gomb látszik, a törlés nem kattintható."""
        self.torles.configure(state="disabled" if fut else "normal")
        if fut:
            self.folyamat.set(0)
            self.leallito.pack(side="right")
            self.folyamat.pack(side="right", padx=10)
        else:
            self.leallito.pack_forget()
            self.folyamat.pack_forget()
            self.fuggo_pont = None

    def folyamat_jelzes(self, kesz: int, osszes: int) -> None:
        self.folyamat.set(kesz / osszes)

    def frissites(self, projekt: Projekt, kuszob_dbm: float) -> None:
        """Teljes újrarajzolás a projekt alapján."""
        self.projekt, self.kuszob_dbm = projekt, kuszob_dbm
        self.abra.clear()
        ax = self.abra.add_subplot()
        rajz.tengely_elokeszitese(ax, projekt.alaprajz)
        rajz.alaprajz_rajzolasa(ax, projekt.alaprajz)
        pontok = rajz.pontok_rajzolasa(ax, projekt.pontok, kuszob_dbm)
        if projekt.router:
            rajz.router_rajzolasa(ax, *projekt.router)
        if self.fuggo_pont:
            ax.scatter(*self.fuggo_pont, s=90, facecolors="none", edgecolors=rajz.SZOVEG,
                       linewidths=1.5, zorder=5)
        if pontok is not None:
            rajz.szinskala_rajzolasa(self.abra, ax, pontok, kuszob_dbm)
        self.ax = ax
        self.abra.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.08)
        self.vaszon.draw_idle()

    def _kattintas(self, esemeny) -> None:
        if esemeny.inaxes is not getattr(self, "ax", None) or esemeny.xdata is None or self.projekt is None:
            return
        x, y = round(float(esemeny.xdata), 2), round(float(esemeny.ydata), 2)
        if not (0 <= x <= self.projekt.alaprajz.szelesseg_m and 0 <= y <= self.projekt.alaprajz.magassag_m):
            return
        if self.mod.get() == MOD_ROUTER:
            self.app.router_beallitasa(x, y)
        else:
            self.fuggo_pont = (x, y)
            self.app.meres_inditasa(x, y, valodi=self.mero_valaszto.get() == "Valódi")

    def _mozgas(self, esemeny) -> None:
        """Egy mérési pont fölött megmutatja a pont adatait az információs sorban."""
        if self.projekt is None or esemeny.inaxes is not getattr(self, "ax", None):
            return
        kozeli = [p for p in self.projekt.pontok
                  if (p.x - esemeny.xdata) ** 2 + (p.y - esemeny.ydata) ** 2 < FOGASI_TAV_M ** 2]
        if not kozeli:
            self.alap_info()
            return
        p = min(kozeli, key=lambda q: (q.x - esemeny.xdata) ** 2 + (q.y - esemeny.ydata) ** 2)
        szoba = self.projekt.alaprajz.szoba_neve(p.x, p.y) or "falon kívül"
        self.info.configure(text=f"{szoba}: {szam(p.dbm)} dBm ({minosites(p.dbm)}), szórás {szam(p.szoras)} dB, "
                                 f"{p.mintak_szama} minta, hely ({szam(p.x)}; {szam(p.y)}) m")
