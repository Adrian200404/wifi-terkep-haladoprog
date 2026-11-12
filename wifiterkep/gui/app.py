"""A főablak: oldalsáv, nézetváltás, projektkezelés és a háttérszálak.

A tkinter csak a saját szálából hívható. A hosszú munka (mérés, tervezés) ezért
háttérszálon fut, hogy az ablak ne fagyjon le, az eredmény pedig egy
queue.Queue sorba kerül, amit a főszál 50 ms-onként kiolvas.
"""
from __future__ import annotations

import queue
import threading
from tkinter import filedialog
from typing import Callable

import customtkinter as ctk

from .. import demo
from .. import elemzes as el
from .. import modell as mod
from ..adatok import AdatHiba, Projekt, projekt_betoltese, projekt_mentese
from ..alaprajz import AlaprajzHiba, alaprajz_betoltese
from ..meres import JelMero, MeresMegszakitva, MeresiHiba, Mero
from ..statisztika import KUSZOB_ALAP_DBM, szam
from . import rajz
from .alaprajz_nezet import AlaprajzNezet
from .csatorna_nezet import CsatornaNezet
from .riport_nezet import RiportNezet
from .terkep_nezet import TerkepNezet

DEMO_NEVEK = {"Lakás demó": "lakas", "Oktatási szint demó": "oktatasi"}
SZIMULALT_IDOKOZ_S = 0.15       # hogy a folyamatjelző a demóban is látsszon


class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=rajz.HATTER)
        self.title("Wi-Fi Térkép")
        self.geometry("1280x760")
        self.minsize(1080, 640)
        ctk.set_appearance_mode("dark")

        self.projekt: Projekt | None = None
        self.szimulalt_mero: Mero | None = None
        self.valodi_mero = JelMero()
        self.eredmeny: el.Eredmeny | None = None
        self.kuszob_dbm = KUSZOB_ALAP_DBM
        self.modszer = "hibrid"
        self.router_db = 1
        self.terv_valtozat = 0          # a már elavult háttérszámítások eredményét eldobjuk
        self.terv_fut = False
        self.leallitas: threading.Event | None = None
        self.sor: queue.Queue = queue.Queue()

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._oldalsav()
        self.tartalom = ctk.CTkFrame(self, fg_color=rajz.HATTER, corner_radius=0)
        self.tartalom.grid(row=0, column=1, sticky="nsew")
        self.tartalom.grid_rowconfigure(0, weight=1)
        self.tartalom.grid_columnconfigure(0, weight=1)

        self.nezetek = {
            "Alaprajz és mérés": AlaprajzNezet(self.tartalom, self),
            "Hőtérkép": TerkepNezet(self.tartalom, self),
            "Csatornák": CsatornaNezet(self.tartalom, self),
            "Riport": RiportNezet(self.tartalom, self),
        }
        for nezet in self.nezetek.values():
            nezet.grid(row=0, column=0, sticky="nsew")
        self.alaprajz_nezet = self.nezetek["Alaprajz és mérés"]
        self.terkep_nezet = self.nezetek["Hőtérkép"]
        self.csatorna_nezet = self.nezetek["Csatornák"]
        self.riport_nezet = self.nezetek["Riport"]

        self.nezet_valtasa("Alaprajz és mérés")
        self.demo_betoltese("Lakás demó")
        self.protocol("WM_DELETE_WINDOW", self._bezaras)
        self.after(50, self._sor_figyelese)

    def _oldalsav(self) -> None:
        sav = ctk.CTkFrame(self, width=236, fg_color=rajz.PANEL, corner_radius=0)
        sav.grid(row=0, column=0, sticky="nsew")
        sav.grid_propagate(False)
        sav.grid_columnconfigure(0, weight=1)
        sav.grid_rowconfigure(9, weight=1)

        ctk.CTkLabel(sav, text="Wi-Fi Térkép", font=ctk.CTkFont(size=22, weight="bold"),
                     text_color=rajz.SZOVEG).grid(row=0, column=0, sticky="w", padx=18, pady=(20, 16))

        self.menu_gombok: dict[str, ctk.CTkButton] = {}
        for sor, nev in enumerate(("Alaprajz és mérés", "Hőtérkép", "Csatornák", "Riport"), start=1):
            gomb = ctk.CTkButton(sav, text=nev, anchor="w", height=36, fg_color="transparent",
                                 text_color=rajz.SZOVEG_HALVANY, hover_color=rajz.PANEL_VILAGOS,
                                 command=lambda n=nev: self.nezet_valtasa(n))
            gomb.grid(row=sor, column=0, sticky="ew", padx=10, pady=2)
            self.menu_gombok[nev] = gomb

        ctk.CTkLabel(sav, text="PROJEKT", font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=rajz.SZOVEG_TOMPA).grid(row=5, column=0, sticky="w", padx=18, pady=(22, 4))
        self.demo_valaszto = ctk.CTkOptionMenu(sav, values=list(DEMO_NEVEK), command=self.demo_betoltese,
                                               fg_color=rajz.PANEL_VILAGOS, button_color=rajz.PANEL_VILAGOS)
        self.demo_valaszto.grid(row=6, column=0, sticky="ew", padx=14, pady=3)

        gombok = (("Alaprajz megnyitása…", self.alaprajz_megnyitasa),
                  ("Projekt megnyitása…", self.projekt_megnyitasa), ("Projekt mentése…", self.projekt_mentese))
        keret = ctk.CTkFrame(sav, fg_color="transparent")
        keret.grid(row=7, column=0, sticky="ew", padx=14)
        keret.grid_columnconfigure(0, weight=1)
        for sor, (szoveg, parancs) in enumerate(gombok):
            ctk.CTkButton(keret, text=szoveg, fg_color=rajz.PANEL_VILAGOS, hover_color=rajz.KIEMELES_SOTET,
                          command=parancs).grid(row=sor, column=0, sticky="ew", pady=3)

        self.allapot_sor = ctk.CTkLabel(sav, text="", anchor="sw", justify="left", wraplength=204,
                                        text_color=rajz.SZOVEG_HALVANY)
        self.allapot_sor.grid(row=10, column=0, sticky="sew", padx=16, pady=14)

    # --- Nézetek és állapot ---

    def nezet_valtasa(self, nev: str) -> None:
        """Előre hozza a nézetet, és a menüben kiemeli az aktív oldalt."""
        self.nezetek[nev].tkraise()
        for gomb_nev, gomb in self.menu_gombok.items():
            aktiv = gomb_nev == nev
            gomb.configure(fg_color=rajz.KIEMELES_SOTET if aktiv else "transparent",
                           text_color=rajz.SZOVEG if aktiv else rajz.SZOVEG_HALVANY)

    def allapot(self, szoveg: str, hiba: bool = False) -> None:
        self.allapot_sor.configure(text=szoveg, text_color=rajz.HIBA if hiba else rajz.SZOVEG_HALVANY)

    def projekt_valtozott(self) -> None:
        """Minden nézet újrarajzolása a projekt módosulása után."""
        self.alaprajz_nezet.frissites(self.projekt, self.kuszob_dbm)
        self.elemzes_frissitese()

    def kuszob_beallitasa(self, kuszob_dbm: float) -> None:
        self.kuszob_dbm = float(kuszob_dbm)
        self.projekt_valtozott()

    def elemzes_frissitese(self, terv_is: bool = True) -> None:
        """A hőtérkép azonnal elkészül, a lassabb routerjavaslat a háttérben."""
        megtartott_terv = self.eredmeny.terv if self.eredmeny and not terv_is else None
        self.eredmeny = None
        if self.projekt.pontok:
            self.eredmeny = el.teljes_elemzes(self.projekt, self.modszer, self.kuszob_dbm, self.router_db,
                                              tervezessel=False)
            self.eredmeny.terv = megtartott_terv
        if terv_is:
            self.terv_valtozat += 1
            self.terv_fut = self.eredmeny is not None and self.eredmeny.modell is not None
            if self.terv_fut:
                self._terv_szamitasa()
        self._nezetek_frissitese()

    def _nezetek_frissitese(self) -> None:
        for nezet in (self.terkep_nezet, self.csatorna_nezet, self.riport_nezet):
            nezet.frissites(self.projekt, self.eredmeny, self.terv_fut)

    def _terv_szamitasa(self) -> None:
        valtozat = self.terv_valtozat
        alaprajz, modell, darab, kuszob = (self.projekt.alaprajz, self.eredmeny.modell,
                                           self.router_db, self.kuszob_dbm)
        self.hatterben(lambda: mod.elhelyezes(alaprajz, modell, darab, kuszob),
                       lambda terv: self._terv_kesz(terv, valtozat),
                       lambda hiba: self._terv_hiba(hiba, valtozat))

    def _terv_kesz(self, terv: mod.ElhelyezesiTerv, valtozat: int) -> None:
        if valtozat != self.terv_valtozat:      # közben új számítás indult
            return
        self.terv_fut = False
        if self.eredmeny is not None:
            self.eredmeny.terv = terv
        self._nezetek_frissitese()

    def _terv_hiba(self, hiba: Exception, valtozat: int) -> None:
        if valtozat == self.terv_valtozat:
            self.terv_fut = False
            self.allapot(f"A routerjavaslat nem készült el: {hiba!r}", hiba=True)
            self._nezetek_frissitese()

    def halozatok_keresese(self) -> None:
        """Környező hálózatok a kiválasztott mérővel; a valódi keresés pár másodperc."""
        valodi = self.alaprajz_nezet.mero_valaszto.get() == "Valódi"
        mero = self.valodi_mero if valodi else self.szimulalt_mero
        if mero is None:
            self.allapot("Ehhez a projekthez nincs szimulált mérő, válaszd a Valódi mérőt.", hiba=True)
            return
        self.allapot("Hálózatok keresése…")
        self.csatorna_nezet.frissito.configure(state="disabled")
        self.hatterben(mero.kornyezo_halozatok, self._kereses_kesz, self._kereses_hiba)

    def _kereses_kesz(self, halozatok: list) -> None:
        self.csatorna_nezet.frissito.configure(state="normal")
        self.projekt.halozatok = halozatok
        self.csatorna_nezet.lista_frissitese()
        self.elemzes_frissitese(terv_is=False)
        self.allapot(f"{len(halozatok)} hálózat található.")

    def _kereses_hiba(self, hiba: Exception) -> None:
        self.csatorna_nezet.frissito.configure(state="normal")
        self.allapot(str(hiba), hiba=True)

    # --- Háttérszálak ---

    def hatterben(self, munka: Callable, kesz: Callable, hiba: Callable) -> None:
        """Háttérszálon futtatja a munkát; a kesz vagy a hiba függvény a főszálon fut le."""
        def futtatas():
            try:
                self.sor.put((kesz, (munka(),)))
            except Exception as kivetel:       # a szál csendes halála helyett a felület jelezze
                self.sor.put((hiba, (kivetel,)))
        threading.Thread(target=futtatas, daemon=True).start()

    def _sor_figyelese(self) -> None:
        """A háttérszálak üzeneteit a főszálon hajtjuk végre."""
        try:
            while True:
                fuggveny, argumentumok = self.sor.get_nowait()
                fuggveny(*argumentumok)
        except queue.Empty:
            pass
        self.after(50, self._sor_figyelese)

    # --- Mérés ---

    def meres_inditasa(self, x: float, y: float, valodi: bool) -> None:
        if self.leallitas is not None:
            self.allapot("Már fut egy mérés.")
            return
        mero = self.valodi_mero if valodi else self.szimulalt_mero
        if mero is None:
            self.allapot("Ehhez a projekthez nincs szimulált mérő, válaszd a Valódi mérőt.", hiba=True)
            return
        self.leallitas = threading.Event()
        leallitas = self.leallitas
        self.alaprajz_nezet.meres_allapot(True)
        self.alaprajz_nezet.frissites(self.projekt, self.kuszob_dbm)
        self.allapot("Mérés folyamatban…")

        def visszajelzes(kesz: int, osszes: int) -> None:
            self.sor.put((self.alaprajz_nezet.folyamat_jelzes, (kesz, osszes)))

        self.hatterben(lambda: mero.pont_merese(x, y, visszajelzes, leallitas),
                       self._meres_kesz, self._meres_hiba)

    def meres_leallitasa(self) -> None:
        if self.leallitas is not None:
            self.leallitas.set()

    def _meres_vege(self) -> None:
        self.leallitas = None
        self.alaprajz_nezet.meres_allapot(False)

    def _meres_kesz(self, pont) -> None:
        self._meres_vege()
        self.projekt.pontok.append(pont)
        if not self.projekt.sajat_ssid:         # a csatornaelemzésből ezt zárjuk ki
            self.projekt.sajat_ssid = pont.ssid
        self.projekt_valtozott()
        self.allapot(f"Mérve: {szam(pont.dbm)} dBm, összesen {len(self.projekt.pontok)} pont.")

    def _meres_hiba(self, hiba: Exception) -> None:
        self._meres_vege()
        self.alaprajz_nezet.frissites(self.projekt, self.kuszob_dbm)
        if isinstance(hiba, MeresMegszakitva):
            self.allapot("A mérés leállítva.")
        elif isinstance(hiba, MeresiHiba):
            self.allapot(str(hiba), hiba=True)
        else:
            self.allapot(f"Váratlan hiba: {hiba!r}", hiba=True)

    def utolso_pont_torlese(self) -> None:
        if self.projekt.pontok:
            self.projekt.pontok.pop()
            self.projekt_valtozott()
            self.allapot(f"Törölve, marad {len(self.projekt.pontok)} pont.")

    def router_beallitasa(self, x: float, y: float) -> None:
        self.projekt.router = (x, y)
        self.projekt_valtozott()
        self.allapot(f"Router bejelölve: ({szam(x)}; {szam(y)}) m.")

    # --- Projektkezelés ---

    def _projekt_beallitasa(self, projekt: Projekt, szimulalt_mero: Mero | None, uzenet: str) -> None:
        self.projekt, self.szimulalt_mero = projekt, szimulalt_mero
        self.alaprajz_nezet.mero_valaszto.set("Szimulált" if szimulalt_mero else "Valódi")
        self.alaprajz_nezet.alap_info()
        self.projekt_valtozott()
        self.allapot(uzenet)

    def demo_betoltese(self, nev: str) -> None:
        projekt, mero = demo.demo_projekt(DEMO_NEVEK[nev])
        mero.idokoz_s = SZIMULALT_IDOKOZ_S
        self._projekt_beallitasa(projekt, mero, f"{nev} betöltve, {len(projekt.pontok)} szimulált pont.")

    def alaprajz_megnyitasa(self) -> None:
        utvonal = filedialog.askopenfilename(title="Alaprajz megnyitása", filetypes=[("Alaprajz (JSON)", "*.json")],
                                             initialdir=demo.ADAT_MAPPA)
        if not utvonal:
            return
        try:
            self._projekt_beallitasa(Projekt(alaprajz_betoltese(utvonal)), None, "Új projekt: kezdheted a mérést.")
        except AlaprajzHiba as hiba:
            self.allapot(str(hiba), hiba=True)

    def projekt_megnyitasa(self) -> None:
        utvonal = filedialog.askopenfilename(title="Projekt megnyitása", filetypes=[("Wi-Fi Térkép projekt", "*.json")])
        if not utvonal:
            return
        try:
            projekt = projekt_betoltese(utvonal)
        except AdatHiba as hiba:
            self.allapot(str(hiba), hiba=True)
            return
        self._projekt_beallitasa(projekt, None, f"Projekt betöltve, {len(projekt.pontok)} pont.")

    def projekt_mentese(self) -> None:
        utvonal = filedialog.asksaveasfilename(title="Projekt mentése", defaultextension=".json",
                                               filetypes=[("Wi-Fi Térkép projekt", "*.json")])
        if not utvonal:
            return
        try:
            projekt_mentese(self.projekt, utvonal)
            self.allapot("A projekt elmentve.")
        except AdatHiba as hiba:
            self.allapot(str(hiba), hiba=True)

    def _bezaras(self) -> None:
        self.meres_leallitasa()
        self.destroy()
