"""A csatorna nézet: csatornánkénti zavar oszlopdiagramon, mellette a hálózatlista."""
from __future__ import annotations

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from ..adatok import Projekt
from ..elemzes import Eredmeny
from ..statisztika import ZAJSZINT_DBM
from . import rajz

SAVOK = {"2,4 GHz": 2.4, "5 GHz": 5.0}
SAV_OSZLOP = "#6f6e66"      # semleges szín: csak az ajánlott csatorna kap kiemelést
FELSO_HATAR_DBM = -30.0


class CsatornaNezet(ctk.CTkFrame):
    def __init__(self, szulo, app):
        super().__init__(szulo, fg_color=rajz.HATTER)
        self.app = app
        self.projekt: Projekt | None = None
        self.eredmeny: Eredmeny | None = None
        self.ax = None
        self.oszlopok: list = []
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        sor = ctk.CTkFrame(self, fg_color="transparent")
        sor.grid(row=0, column=0, columnspan=2, sticky="ew", padx=20, pady=(16, 8))
        self.sav = ctk.CTkSegmentedButton(sor, values=list(SAVOK), command=lambda _: self._rajzolas())
        self.sav.set("2,4 GHz")
        self.sav.pack(side="left")
        self.frissito = ctk.CTkButton(sor, text="Hálózatok keresése", width=150, fg_color=rajz.PANEL_VILAGOS,
                                      hover_color=rajz.KIEMELES_SOTET, command=self.app.halozatok_keresese)
        self.frissito.pack(side="left", padx=(14, 0))
        self.ajanlas = ctk.CTkLabel(sor, text="", text_color=rajz.SZOVEG,
                                    font=ctk.CTkFont(size=15, weight="bold"))
        self.ajanlas.pack(side="right")

        self.abra = Figure(facecolor=rajz.HATTER)
        self.vaszon = FigureCanvasTkAgg(self.abra, master=self)
        self.vaszon.get_tk_widget().configure(bg=rajz.HATTER, highlightthickness=0)
        self.vaszon.get_tk_widget().grid(row=1, column=0, sticky="nsew", padx=(16, 8))
        self.vaszon.mpl_connect("motion_notify_event", self._mozgas)

        self.lista = ctk.CTkScrollableFrame(self, width=270, fg_color=rajz.PANEL, label_text="Látható hálózatok",
                                            label_fg_color=rajz.PANEL_VILAGOS)
        self.lista.grid(row=1, column=0 + 1, sticky="ns", padx=(0, 20))
        self.lista.grid_columnconfigure(0, weight=1)

        self.info = ctk.CTkLabel(self, anchor="w", text_color=rajz.SZOVEG_HALVANY, height=30)
        self.info.grid(row=2, column=0, columnspan=2, sticky="ew", padx=20, pady=(4, 10))

    def frissites(self, projekt: Projekt, eredmeny: Eredmeny | None, terv_fut: bool = False) -> None:
        elozo = self.projekt.halozatok if self.projekt else None
        self.projekt, self.eredmeny = projekt, eredmeny
        if elozo is not projekt.halozatok or len(self.lista.winfo_children()) == 0:
            self._lista_kitoltese(projekt)
        self._rajzolas()

    def lista_frissitese(self) -> None:
        """Új keresés után a lista akkor is épüljön újra, ha a projekt ugyanaz."""
        self._lista_kitoltese(self.projekt)

    def _lista_kitoltese(self, projekt: Projekt) -> None:
        for elem in self.lista.winfo_children():
            elem.destroy()
        if not projekt.halozatok:
            ctk.CTkLabel(self.lista, text="Nincs adat. Indíts keresést.",
                         text_color=rajz.SZOVEG_TOMPA).grid(row=0, column=0, pady=10)
            return
        for sor, h in enumerate(sorted(projekt.halozatok, key=lambda h: -h.dbm)):
            sajat = bool(projekt.sajat_ssid) and h.ssid == projekt.sajat_ssid
            nev = (h.ssid or "(rejtett hálózat)") + (" (saját)" if sajat else "")
            ctk.CTkLabel(self.lista, text=nev[:26], anchor="w", height=22,
                         text_color=rajz.SZOVEG if sajat else rajz.SZOVEG_HALVANY).grid(
                row=sor, column=0, sticky="ew", padx=(6, 4))
            ctk.CTkLabel(self.lista, text=f"{h.csatorna:>3}. cs.  {h.dbm:.0f} dBm", anchor="e", height=22,
                         text_color=rajz.SZOVEG_TOMPA).grid(row=sor, column=1, sticky="e", padx=(0, 6))

    def _sajat_csatornak(self, sav: float) -> set[int]:
        p = self.projekt
        return {h.csatorna for h in p.halozatok if h.sav_ghz == sav and p.sajat_ssid and h.ssid == p.sajat_ssid}

    def _rajzolas(self) -> None:
        self.abra.clear()
        self.ax = None
        self.oszlopok = []
        e, sav = self.eredmeny, SAVOK[self.sav.get()]
        adatok = e.csatornak.get(sav) if e else None
        if not adatok:
            self.ajanlas.configure(text="")
            self.info.configure(text="Ezen a sávon nincs látható hálózat, vagy még nincs mérés.")
            self.vaszon.draw_idle()
            return
        ajanlott = e.ajanlasok[sav]
        sajat = self._sajat_csatornak(sav)
        self.ajanlas.configure(text=f"Ajánlott csatorna: {ajanlott.csatorna}")

        ax = self.ax = self.abra.add_subplot()
        ax.set_facecolor(rajz.HATTER)
        helyek = list(range(len(adatok)))
        magassag = [d.interferencia_dbm - ZAJSZINT_DBM for d in adatok]
        szinek = [rajz.KIEMELES if d is ajanlott else SAV_OSZLOP for d in adatok]
        self.oszlopok = ax.bar(helyek, magassag, bottom=ZAJSZINT_DBM, width=0.62, color=szinek, zorder=2)
        for hely, d in zip(helyek, adatok):
            felirat = []
            if d is ajanlott:
                felirat.append("ajánlott")
            if d.csatorna in sajat:
                felirat.append("saját")
            if felirat:
                ax.text(hely, max(d.interferencia_dbm, ZAJSZINT_DBM) + 1.2, "\n".join(felirat), ha="center",
                        va="bottom", color=rajz.SZOVEG, fontsize=9, fontfamily=rajz.BETU, zorder=3)
        ax.set_xticks(helyek, [str(d.csatorna) for d in adatok], fontfamily=rajz.BETU)
        ax.set_ylim(ZAJSZINT_DBM, FELSO_HATAR_DBM)
        ax.set_xlabel("Csatorna", color=rajz.SZOVEG_HALVANY, fontsize=9, fontfamily=rajz.BETU)
        ax.set_ylabel("Zavaró teljesítmény (dBm)", color=rajz.SZOVEG_HALVANY, fontsize=9, fontfamily=rajz.BETU)
        ax.tick_params(colors=rajz.SZOVEG_HALVANY, labelsize=9, length=0)
        ax.grid(axis="y", color=rajz.PANEL_VILAGOS, linewidth=0.8, zorder=1)
        for oldal in ax.spines.values():
            oldal.set_visible(False)
        self.abra.subplots_adjust(left=0.08, right=0.99, top=0.97, bottom=0.11)
        self.alap_info()
        self.vaszon.draw_idle()

    def alap_info(self) -> None:
        sav = SAVOK[self.sav.get()]
        szoveg = "Minél alacsonyabb az oszlop, annál kisebb a zavar. "
        szoveg += "Vidd az egeret egy oszlop fölé a részletekhez."
        if sav == 5.0 and self.eredmeny and self.eredmeny.ajanlasok.get(sav) and self.eredmeny.ajanlasok[sav].dfs:
            szoveg = "Az ajánlott csatorna DFS-es: radar észlelésekor a router csatornát válthat. " + szoveg
        self.info.configure(text=szoveg)

    def _mozgas(self, esemeny) -> None:
        if self.ax is None or esemeny.inaxes is not self.ax or esemeny.xdata is None:
            return
        adatok = self.eredmeny.csatornak[SAVOK[self.sav.get()]]
        i = int(round(esemeny.xdata))
        if not 0 <= i < len(adatok):
            self.alap_info()
            return
        d = adatok[i]
        zavar = f"{d.interferencia_dbm:.0f} dBm" if d.interferencia_mw > 0 else "nincs mérhető"
        dfs = ", DFS-csatorna" if d.dfs else ""
        self.info.configure(text=f"{d.csatorna}. csatorna: zavar {zavar}, {d.zavarok_szama} hálózat fedi át{dfs}")
