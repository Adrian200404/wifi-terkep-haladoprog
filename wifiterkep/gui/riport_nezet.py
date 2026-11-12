"""A riport nézet: szöveges összefoglaló és exportálás (TXT, PNG, CSV)."""
from __future__ import annotations

from tkinter import filedialog

import customtkinter as ctk

from ..adatok import AdatHiba, Projekt, pontok_exportja_csv
from ..elemzes import Eredmeny, szoveges_riport
from . import rajz


class RiportNezet(ctk.CTkFrame):
    def __init__(self, szulo, app):
        super().__init__(szulo, fg_color=rajz.HATTER)
        self.app = app
        self.projekt: Projekt | None = None
        self.eredmeny: Eredmeny | None = None
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        sor = ctk.CTkFrame(self, fg_color="transparent")
        sor.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))
        for szoveg, parancs in (("Riport mentése (TXT)", self.txt_mentese),
                                ("Hőtérkép mentése (PNG)", self.png_mentese),
                                ("Mérések mentése (CSV)", self.csv_mentese)):
            ctk.CTkButton(sor, text=szoveg, width=170, fg_color=rajz.PANEL_VILAGOS,
                          hover_color=rajz.KIEMELES_SOTET, command=parancs).pack(side="left", padx=(0, 8))

        self.szoveg = ctk.CTkTextbox(self, fg_color=rajz.PANEL, text_color=rajz.SZOVEG, wrap="word",
                                     font=ctk.CTkFont(size=15), corner_radius=8)
        self.szoveg.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 16))

    def riport_szovege(self) -> str:
        if self.eredmeny is None:
            return "Még nincs mérés, ezért nincs mit összefoglalni."
        return szoveges_riport(self.projekt, self.eredmeny)

    def frissites(self, projekt: Projekt, eredmeny: Eredmeny | None, terv_fut: bool = False) -> None:
        self.projekt, self.eredmeny = projekt, eredmeny
        self.szoveg.configure(state="normal")
        self.szoveg.delete("1.0", "end")
        self.szoveg.insert("1.0", self.riport_szovege())
        self.szoveg.configure(state="disabled")

    def _mentes(self, cim: str, kiterjesztes: str, tipus: str, muvelet) -> None:
        """Mentési párbeszéd; a fájlhibák nem állítják le az appot, csak jelzést adnak."""
        utvonal = filedialog.asksaveasfilename(title=cim, defaultextension=kiterjesztes,
                                               filetypes=[(tipus, f"*{kiterjesztes}")])
        if not utvonal:
            return
        try:
            muvelet(utvonal)
            self.app.allapot("A fájl elmentve.")
        except (OSError, AdatHiba) as hiba:
            self.app.allapot(f"A mentés nem sikerült: {hiba}", hiba=True)

    def txt_mentese(self) -> None:
        def iras(utvonal: str) -> None:
            with open(utvonal, "w", encoding="utf-8") as fajl:
                fajl.write(self.riport_szovege() + "\n")
        self._mentes("Riport mentése", ".txt", "Szövegfájl", iras)

    def png_mentese(self) -> None:
        if self.eredmeny is None:
            self.app.allapot("Még nincs hőtérkép.", hiba=True)
            return
        abra = self.app.terkep_nezet.abra
        self._mentes("Hőtérkép mentése", ".png", "PNG kép",
                     lambda utvonal: abra.savefig(utvonal, dpi=200, facecolor=abra.get_facecolor()))

    def csv_mentese(self) -> None:
        self._mentes("Mérések mentése", ".csv", "CSV fájl",
                     lambda utvonal: pontok_exportja_csv(self.projekt.pontok, utvonal))
