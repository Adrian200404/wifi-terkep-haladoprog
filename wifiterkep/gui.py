"""A grafikus felület: egy customtkinter ablak négy füllel.

    Mérés      – alaprajz; kattintás = mérés ott, vagy a router helyének megadása
    Hőtérkép   – a becsült jel az egész alaprajzon, routerjavaslat
    Csatornák  – csatornánkénti zavar, ajánlott csatorna
    Riport     – szöveges összefoglaló, mentés fájlba

A mérés másodpercekig tart, ezért háttérszálon fut, hogy az ablak ne fagyjon le.
A tkinter csak a saját szálából hívható, ezért a háttérszál az eredményt egy
sorba (queue) teszi, a főablak pedig 100 ms-onként kiolvassa.
"""
import queue
import threading
from statistics import StatisticsError
from pathlib import Path
from tkinter import TclError, filedialog

import customtkinter as ctk
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from PIL import Image

from . import demo, elemzes, ertekeles, gui_rajz as rajz, modell
from .adatok import AdatHiba, Projekt, pontok_csv_be, projekt_betoltese, projekt_mentese
from .alaprajz import AlaprajzHiba, alaprajz_betoltese
from .demo import ADAT_MAPPA, demo_projekt
from .meres import MeresiHiba, ValodiMero, minosites, mw_bol_dbm

DEMOK = {"Lakás demó": "lakas", "Oktatási szint demó": "oktatasi"}
KEPEK = Path(__file__).resolve().parent / "kepek"     # a logó helye


class App(ctk.CTk):
    """A főablak."""

    def __init__(self):
        """Felépíti az ablakot, és betölti a lakás demót."""
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title("Wi-Fi Térkép")
        try:
            self.iconbitmap(str(KEPEK / "logo.ico"))     # ablakikon (Windowson)
        except TclError:
            pass                                         # más rendszeren ikon nélkül fut
        self.geometry("1200x780")

        # A program állapota
        self.projekt = None
        self.szimulalt_mero = None          # csak a demóknál van
        self.valodi_mero = ValodiMero()
        self.e = None                       # az utolsó elemzés eredménye (szótár)
        self.javaslat = None                # az utolsó routerjavaslat
        self.proba = None                   # a próba-router helye (x, y)
        self.ml = None                      # a modellek összehasonlítása (gépi tanulás)
        self.proba_mod = False              # most a térképre kattintva lehet-e próba-routert lerakni
        self.fut = False                    # fut-e éppen mérés vagy keresés
        self.sor = queue.Queue()            # a háttérszálak ide teszik az eredményt
        self.idozito = None                 # a küszöbcsúszka késleltetéséhez

        # A felület felépítése
        self.felso_sav()
        self.fulek = ctk.CTkTabview(self)
        self.fulek.pack(fill="both", expand=True, padx=10, pady=(0, 4))
        self.meres_ful(self.fulek.add("Mérés"))
        self.terkep_ful(self.fulek.add("Hőtérkép"))
        self.csatorna_ful(self.fulek.add("Csatornák"))
        self.riport_ful(self.fulek.add("Riport"))
        self.allapot = ctk.CTkLabel(self, text="", anchor="w")
        self.allapot.pack(fill="x", padx=16, pady=(0, 8))

        self.demo_betoltese("Lakás demó")
        self.after(100, self.sor_figyelese)

    # ---------- A felület részei ----------

    def felso_sav(self):
        """Demóválasztó és a projektgombok az ablak tetején."""
        sav = ctk.CTkFrame(self, fg_color="transparent")
        sav.pack(fill="x", padx=14, pady=(10, 0))
        logo = ctk.CTkImage(Image.open(KEPEK / "logo.png"), size=(34, 34))
        ctk.CTkLabel(sav, image=logo, text="  Wi-Fi Térkép", compound="left",
                     font=ctk.CTkFont(size=20, weight="bold")).pack(side="left")
        self.demo_valaszto = ctk.CTkOptionMenu(sav, values=list(DEMOK), command=self.demo_betoltese)
        self.demo_valaszto.pack(side="left", padx=(20, 6))
        ctk.CTkButton(sav, text="Alaprajz megnyitása…", command=self.alaprajz_megnyitasa).pack(side="left", padx=6)
        ctk.CTkButton(sav, text="Projekt megnyitása…", command=self.projekt_megnyitasa).pack(side="left", padx=6)
        ctk.CTkButton(sav, text="Projekt mentése…", command=self.projekt_mentese).pack(side="left", padx=6)

    def uj_vaszon(self, szulo):
        """Egy matplotlib rajzlap a fülön belül."""
        abra = Figure(facecolor=rajz.HATTER)
        vaszon = FigureCanvasTkAgg(abra, master=szulo)
        vaszon.get_tk_widget().pack(fill="both", expand=True)
        return abra, vaszon

    def meres_ful(self, ful):
        """A Mérés fül: módválasztó, mérőválasztó, alaprajz, alul a pontok adatai."""
        sor = ctk.CTkFrame(ful, fg_color="transparent")
        sor.pack(fill="x", pady=(0, 6))
        self.mod = ctk.CTkSegmentedButton(sor, values=["Mérés", "Router valódi helye"])
        self.mod.set("Mérés")
        self.mod.pack(side="left")
        ctk.CTkLabel(sor, text="Mérő:").pack(side="left", padx=(20, 6))
        self.mero_valaszto = ctk.CTkSegmentedButton(sor, values=["Szimulált", "Valódi"])
        self.mero_valaszto.pack(side="left")
        ctk.CTkButton(sor, text="Utolsó pont törlése", command=self.utolso_torlese).pack(side="left", padx=20)
        self.meres_abra, self.meres_vaszon = self.uj_vaszon(ful)
        self.meres_vaszon.mpl_connect("button_press_event", self.kattintas)
        self.meres_vaszon.mpl_connect("motion_notify_event", self.eger_mozgas)
        self.meres_info = ctk.CTkLabel(ful, text="Kattints az alaprajzra a méréshez.", anchor="w")
        self.meres_info.pack(fill="x")

    def terkep_ful(self, ful):
        """A Hőtérkép fül: módszerválasztó, küszöbcsúszka, Routerjavaslat gomb, térkép."""
        sor = ctk.CTkFrame(ful, fg_color="transparent")
        sor.pack(fill="x", pady=(0, 6))
        self.modszer = ctk.CTkSegmentedButton(sor, values=["Fizikai modell", "IDW"],
                                              command=lambda _: self.frissites())
        self.modszer.set("Fizikai modell")
        self.modszer.pack(side="left")
        self.kuszob_felirat = ctk.CTkLabel(sor, text="Küszöb: -67 dBm", width=120)
        self.kuszob_felirat.pack(side="left", padx=(20, 4))
        self.kuszob = ctk.CTkSlider(sor, from_=-85, to=-50, number_of_steps=35, width=160,
                                    command=self.kuszob_valtozott)
        self.kuszob.set(-67)
        self.kuszob.pack(side="left")
        ctk.CTkButton(sor, text="Routerjavaslat", width=120, command=self.routerjavaslat).pack(side="left", padx=(16, 10))
        self.proba_gomb = ctk.CTkButton(sor, text="Próba-router", width=150,
                                        command=lambda: self.proba_mod_beallitasa(not self.proba_mod))
        self.proba_gomb.pack(side="left")
        ctk.CTkButton(sor, text="Próba törlése", width=110, command=self.proba_torlese).pack(side="left", padx=(10, 0))
        ctk.CTkButton(sor, text="Demó újramérése", width=130, command=self.demo_ujramerese).pack(side="left", padx=(10, 0))
        self.kartyak = ctk.CTkLabel(ful, text="", font=ctk.CTkFont(size=15, weight="bold"), anchor="w")
        self.kartyak.pack(fill="x", pady=(0, 4))
        self.terkep_abra, self.terkep_vaszon = self.uj_vaszon(ful)
        self.terkep_vaszon.mpl_connect("button_press_event", self.terkep_kattintas)
        self.gyenge_info = ctk.CTkLabel(ful, text="", anchor="w", justify="left", wraplength=1100)
        self.gyenge_info.pack(fill="x")

    def csatorna_ful(self, ful):
        """A Csatornák fül: sávválasztó, Hálózatok keresése gomb, oszlopdiagram."""
        sor = ctk.CTkFrame(ful, fg_color="transparent")
        sor.pack(fill="x", pady=(0, 6))
        self.sav = ctk.CTkSegmentedButton(sor, values=["2,4 GHz", "5 GHz"], command=lambda _: self.csatorna_rajz())
        self.sav.set("2,4 GHz")
        self.sav.pack(side="left")
        ctk.CTkButton(sor, text="Hálózatok keresése", command=self.halozatok_keresese).pack(side="left", padx=20)
        self.ajanlas_felirat = ctk.CTkLabel(sor, text="", font=ctk.CTkFont(size=15, weight="bold"))
        self.ajanlas_felirat.pack(side="right")
        self.csatorna_abra, self.csatorna_vaszon = self.uj_vaszon(ful)

    def riport_ful(self, ful):
        """A Riport fül: mentőgombok és a szöveges összefoglaló."""
        sor = ctk.CTkFrame(ful, fg_color="transparent")
        sor.pack(fill="x", pady=(0, 6))
        ctk.CTkButton(sor, text="Riport mentése (TXT)", command=self.txt_mentese).pack(side="left")
        ctk.CTkButton(sor, text="Hőtérkép mentése (PNG)", command=self.png_mentese).pack(side="left", padx=10)
        ctk.CTkButton(sor, text="Mérések mentése (CSV)", command=self.csv_mentese).pack(side="left")
        ctk.CTkButton(sor, text="Modellek összehasonlítása (ML)", fg_color="#3a4a5c",
                      command=self.ml_osszehasonlitas).pack(side="left", padx=10)
        self.riport_szoveg = ctk.CTkTextbox(ful, font=ctk.CTkFont(size=15), wrap="word")
        self.riport_szoveg.pack(fill="both", expand=True)

    # ---------- Számolás és rajzolás ----------

    def uzenet(self, szoveg, hiba=False):
        """Üzenet az ablak alján (a hiba narancssárgán)."""
        self.allapot.configure(text=szoveg, text_color="#ec835a" if hiba else "#c3c2b7")

    def projekt_valtozott(self):
        """Új mérés, új routerhely vagy új projekt: a régi javaslat már nem érvényes."""
        self.javaslat = None
        self.ml = None
        self.frissites()

    def frissites(self):
        """Mindent újraszámol, és minden fület újrarajzol."""
        modszer = "modell" if self.modszer.get() == "Fizikai modell" else "idw"
        if self.projekt.pontok:
            self.e = elemzes.elemzes(self.projekt, modszer, self.kuszob.get())
        else:
            self.e = None
        self.meres_rajz()
        self.terkep_rajz()
        self.csatorna_rajz()
        self.riport_frissites()

    def meres_rajz(self):
        """A Mérés fül rajza: alaprajz, mérési pontok, router."""
        abra = self.meres_abra
        abra.clear()
        ax = abra.add_subplot()
        rajz.uj_rajz(ax, self.projekt.alaprajz)
        rajz.alaprajz_rajzolasa(ax, self.projekt.alaprajz)
        kep = rajz.pontok_rajzolasa(ax, self.projekt.pontok, self.kuszob.get())
        if self.projekt.router:
            rajz.router_rajzolasa(ax, self.projekt.router, "Router")
        if kep is not None:
            rajz.szinskala_rajzolasa(abra, ax, kep, self.kuszob.get())
        abra.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.08)
        self.meres_ax = ax
        self.meres_vaszon.draw_idle()

    def terkep_rajz(self):
        """A Hőtérkép fül rajza és kulcsszámai: hőtérkép, küszöbvonal, router, javasolt hely."""
        abra = self.terkep_abra
        abra.clear()
        if self.e is None:
            self.kartyak.configure(text="A hőtérképhez legalább egy mérés kell.")
            self.gyenge_info.configure(text="")
            self.terkep_vaszon.draw_idle()
            return
        e, alaprajz = self.e, self.projekt.alaprajz
        # Ha van próba-router (és modell), a térkép az ő becsült jelét mutatja.
        terkep_kep, proba_lefedettseg = e["terkep"], None
        if self.proba and e["modell"] is not None:
            terkep_kep, proba_lefedettseg = elemzes.proba_router(self.projekt, e, self.proba)
        ax = abra.add_subplot()
        rajz.uj_rajz(ax, alaprajz)
        kep = ax.imshow(terkep_kep, extent=(0, alaprajz.szelesseg_m, alaprajz.magassag_m, 0),
                        cmap=rajz.SZINSKALA, norm=rajz.norma(e["kuszob"]), interpolation="bilinear")
        # A küszöb határa szaggatott vonallal (így színek nélkül is látszik).
        if np.nanmin(terkep_kep) < e["kuszob"] < np.nanmax(terkep_kep):
            ax.contour(e["X"], e["Y"], terkep_kep, levels=[e["kuszob"]], colors=rajz.SZOVEG,
                       linewidths=1, linestyles="--")
        rajz.alaprajz_rajzolasa(ax, alaprajz, kitoltve=False)
        rajz.pontok_rajzolasa(ax, self.projekt.pontok, e["kuszob"], meret=20)
        if e["modell"] is not None:
            felirat = "Router" if self.projekt.router else "Router (becsült)"
            rajz.router_rajzolasa(ax, e["modell"].router, felirat)
        if self.javaslat:
            rajz.router_rajzolasa(ax, self.javaslat["hely"], "Javasolt hely", javaslat=True)
        if proba_lefedettseg is not None:
            rajz.proba_rajzolasa(ax, self.proba)
        rajz.szinskala_rajzolasa(abra, ax, kep, e["kuszob"])
        self.terkep_ax = ax
        abra.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.08)
        self.terkep_vaszon.draw_idle()

        # A kulcsszámok és a gyenge szobák.
        szoveg = f"Lefedettség: {e['lefedettseg']:.0%}     Átlagjel: {elemzes.szam(e['atlag'])} dBm"
        if self.javaslat:
            szoveg += f"     Javasolt hellyel: {self.javaslat['lefedettseg']:.0%}"
        if proba_lefedettseg is not None:
            szoveg += f"     Próba-routerrel: {proba_lefedettseg:.0%}"
        self.kartyak.configure(text=szoveg)
        gyenge = ", ".join(nev for nev, _ in e["gyenge_szobak"]) or "nincs"
        info = f"Gyenge szobák: {gyenge}" + (f"   ({e['uzenet']})" if e["uzenet"] else "")
        if proba_lefedettseg is not None:
            info = "A térkép a próba-router becsült jelét mutatja (a betanított modellel).   " + info
        self.gyenge_info.configure(text=info)

    def csatorna_rajz(self):
        """A Csatornák fül oszlopdiagramja: csatornánként a zavar, az ajánlott kék."""
        abra = self.csatorna_abra
        abra.clear()
        sav = 2.4 if self.sav.get() == "2,4 GHz" else 5.0
        if self.e is None or sav not in self.e["zavar"]:
            self.ajanlas_felirat.configure(text="Ezen a sávon nincs adat.")
            self.csatorna_vaszon.draw_idle()
            return
        zavar, ajanlott = self.e["zavar"][sav], self.e["ajanlas"][sav]
        csatornak = list(zavar)
        dbm_ertekek = [mw_bol_dbm(zavar[c]) for c in csatornak]     # a zavar mW-ban van
        ax = abra.add_subplot()
        ax.set_facecolor(rajz.HATTER)
        szinek = [rajz.KIEMELES if c == ajanlott else "#6f6e66" for c in csatornak]
        helyek = range(len(csatornak))
        ax.bar(helyek, [d + 100 for d in dbm_ertekek], bottom=-100, color=szinek, width=0.6)
        ax.set_xticks(list(helyek), [str(c) for c in csatornak])
        ax.set_ylim(-100, -30)
        ax.set_xlabel("Csatorna", color=rajz.HALVANY)
        ax.set_ylabel("Zavarás (dBm), alacsonyabb = jobb", color=rajz.HALVANY)
        ax.tick_params(colors=rajz.HALVANY)
        for oldal in ax.spines.values():
            oldal.set_visible(False)
        abra.subplots_adjust(left=0.08, right=0.99, top=0.97, bottom=0.11)
        self.csatorna_vaszon.draw_idle()
        self.ajanlas_felirat.configure(text=f"Ajánlott csatorna: {ajanlott}")

    def ml_osszehasonlitas(self):
        """A négy jóslómódszer kiértékelése keresztvalidációval; az eredmény a riport végére kerül."""
        try:
            self.ml = ertekeles.osszehasonlitas(self.projekt, self.kuszob.get())
        except (ValueError, StatisticsError):
            self.uzenet("Az összehasonlításhoz legalább 6 mérés kell.", hiba=True)
            return
        self.riport_frissites()
        legjobb = min(self.ml, key=lambda e: e["rmse"])
        self.uzenet(f"Modellek összehasonlítva: a legjobb a {legjobb['nev']}.")

    def riport_frissites(self):
        """A Riport fül szövegének frissítése."""
        if self.e is None:
            szoveg = "Még nincs mérés."
        else:
            szoveg = elemzes.riport(self.projekt, self.e, self.javaslat)
            if self.ml:
                szoveg += "\n\n" + ertekeles.szoveg(self.ml)
        self.riport_szoveg.configure(state="normal")
        self.riport_szoveg.delete("1.0", "end")
        self.riport_szoveg.insert("1.0", szoveg)
        self.riport_szoveg.configure(state="disabled")

    # ---------- Események ----------

    def kattintas(self, esemeny):
        """Kattintás az alaprajzon: mérés vagy a router helyének megadása."""
        if esemeny.inaxes is not self.meres_ax or esemeny.xdata is None:
            return
        x, y = round(esemeny.xdata, 2), round(esemeny.ydata, 2)
        if not self.projekt.alaprajz.szoba_neve(x, y):
            return
        if self.mod.get() == "Router valódi helye":
            self.projekt.router = (x, y)
            self.uzenet(f"Router valódi helye: ({elemzes.szam(x)}; {elemzes.szam(y)}) m")
            self.projekt_valtozott()
        else:
            self.meres_inditasa(x, y)

    def eger_mozgas(self, esemeny):
        """Ha az egér egy mérési pont fölött van, kiírjuk a pont adatait."""
        if esemeny.inaxes is not self.meres_ax or esemeny.xdata is None:
            return
        for p in self.projekt.pontok:
            if (p.x - esemeny.xdata) ** 2 + (p.y - esemeny.ydata) ** 2 < 0.3:
                szoba = self.projekt.alaprajz.szoba_neve(p.x, p.y)
                self.meres_info.configure(text=f"{szoba}: {elemzes.szam(p.dbm)} dBm ({minosites(p.dbm)}), "
                                               f"szórás {elemzes.szam(p.szoras)} dB")
                return
        self.meres_info.configure(text="Kattints az alaprajzra a méréshez.")

    def kuszob_valtozott(self, ertek):
        """A csúszka húzása közben csak a feliratot frissítjük; a számolás 0,3 s nyugalom után jön."""
        self.kuszob_felirat.configure(text=f"Küszöb: {ertek:.0f} dBm")
        if self.idozito:
            self.after_cancel(self.idozito)
        self.idozito = self.after(300, self.projekt_valtozott)

    def routerjavaslat(self):
        """A legjobb routerhely kiszámolása (a betanított modellel)."""
        if self.e is None or self.e["modell"] is None:
            self.uzenet("A routerjavaslathoz modell kell: legalább 3 mérés és a router helye.", hiba=True)
            return
        self.uzenet("Routerjavaslat számolása…")
        self.update_idletasks()
        self.javaslat = modell.routerjavaslat(self.e["modell"], self.kuszob.get())
        self.uzenet(f"Javasolt hely: ({elemzes.szam(self.javaslat['hely'][0])}; "
                    f"{elemzes.szam(self.javaslat['hely'][1])}) m")
        self.frissites()

    def proba_mod_beallitasa(self, be):
        """A próba-router mód be- vagy kikapcsolása (a gomb felirata és színe is változik)."""
        self.proba_mod = be
        alap = ctk.ThemeManager.theme["CTkButton"]["fg_color"]
        self.proba_gomb.configure(text="Kattints a térképre…" if be else "Próba-router",
                                  fg_color="#c98a12" if be else alap)

    def terkep_kattintas(self, esemeny):
        """Próba-router módban a hőtérképre kattintva oda kerül a próba-router."""
        if not self.proba_mod or self.e is None or esemeny.inaxes is not getattr(self, "terkep_ax", None):
            return
        x, y = round(esemeny.xdata, 2), round(esemeny.ydata, 2)
        if not self.projekt.alaprajz.szoba_neve(x, y):
            return
        self.proba_mod_beallitasa(False)
        if self.e["modell"] is None:
            self.uzenet("A próba-routerhez modell kell: legalább 3 mérés és a router helye.", hiba=True)
            return
        self.proba = (x, y)
        szoveg = f"Próba-router: ({elemzes.szam(x)}; {elemzes.szam(y)}) m."
        if self.szimulalt_mero is not None:
            # A demóban a szimulált router is ide kerül: az új mérések már innen mérnek.
            demo.router_athelyezese(self.szimulalt_mero, self.proba)
            szoveg += " A demóban az új mérések már innen mérnek; a régi pontokat a Demó újramérése méri újra."
        self.uzenet(szoveg)
        self.frissites()

    def proba_torlese(self):
        """A próba-router eltávolítása: a térkép újra a mérésekből készül."""
        self.proba = None
        self.frissites()

    def demo_ujramerese(self):
        """A demóban az összes pont újramérése a próba-router helyéről."""
        if self.szimulalt_mero is None or self.proba is None:
            self.uzenet("Ez a demóban működik, miután letettél egy próba-routert.", hiba=True)
            return
        demo.demo_ujramerese(self.projekt, self.szimulalt_mero)
        self.proba = None
        self.uzenet(f"A demó {len(self.projekt.pontok)} pontja újramérve; a router most itt van.")
        self.projekt_valtozott()

    def utolso_torlese(self):
        """Az utoljára mért pont törlése (ha rossz helyre kattintottál)."""
        if self.projekt.pontok:
            self.projekt.pontok.pop()
            self.projekt_valtozott()

    # ---------- Háttérszálak (mérés, hálózatkeresés) ----------

    def aktualis_mero(self):
        """A kiválasztott mérő: a valódi, vagy a demó szimulált mérője."""
        if self.mero_valaszto.get() == "Valódi":
            return self.valodi_mero
        return self.szimulalt_mero

    def meres_inditasa(self, x, y):
        """Mérés indítása háttérszálon az (x, y) pontban; az eredmény a sorba kerül."""
        mero = self.aktualis_mero()
        if self.fut or mero is None:
            self.uzenet("Most nem lehet mérni (fut egy mérés, vagy nincs szimulált mérő).", hiba=True)
            return
        self.fut = True
        self.uzenet("Mérés folyamatban…")
        varakozas = 1.0 if mero is self.valodi_mero else 0.1

        def hatter():
            """Ez fut a háttérszálon: elvégzi a lassú munkát, és az eredményt a sorba teszi."""
            try:
                self.sor.put(("pont", mero.pont_merese(x, y, varakozas=varakozas)))
            except MeresiHiba as hiba:
                self.sor.put(("hiba", str(hiba)))
        threading.Thread(target=hatter, daemon=True).start()

    def halozatok_keresese(self):
        """A környező hálózatok lekérése háttérszálon; az eredmény a sorba kerül."""
        mero = self.aktualis_mero()
        if self.fut or mero is None:
            return
        self.fut = True
        self.uzenet("Hálózatok keresése…")

        def hatter():
            """Ez fut a háttérszálon: elvégzi a lassú munkát, és az eredményt a sorba teszi."""
            try:
                self.sor.put(("halozatok", mero.kornyezo_halozatok()))
            except MeresiHiba as hiba:
                self.sor.put(("hiba", str(hiba)))
        threading.Thread(target=hatter, daemon=True).start()

    def sor_figyelese(self):
        """100 ms-onként megnézi, hozott-e eredményt egy háttérszál."""
        while not self.sor.empty():
            tipus, adat = self.sor.get()
            self.fut = False
            if tipus == "pont":
                self.projekt.pontok.append(adat)
                self.uzenet(f"Mérve: {elemzes.szam(adat.dbm)} dBm, összesen {len(self.projekt.pontok)} pont.")
                self.projekt_valtozott()
            elif tipus == "halozatok":
                self.projekt.halozatok = adat
                self.uzenet(f"{len(adat)} hálózat található.")
                self.frissites()
            else:
                self.uzenet(adat, hiba=True)
        self.after(100, self.sor_figyelese)

    # ---------- Projektek és fájlok ----------

    def projekt_beallitasa(self, projekt, szimulalt_mero, uzenet):
        """Új projekt beállítása (demó, alaprajz vagy megnyitott fájl után)."""
        self.projekt = projekt
        self.szimulalt_mero = szimulalt_mero
        self.proba = None
        self.proba_mod_beallitasa(False)
        self.mero_valaszto.set("Szimulált" if szimulalt_mero else "Valódi")
        self.uzenet(uzenet)
        self.projekt_valtozott()

    def demo_betoltese(self, nev):
        """Egy demó betöltése a legördülő menüből."""
        projekt, mero = demo_projekt(DEMOK[nev])
        self.projekt_beallitasa(projekt, mero, f"{nev} betöltve, {len(projekt.pontok)} szimulált mérés.")

    def alaprajz_megnyitasa(self):
        """Új, üres projekt egy alaprajzfájlból (JSON)."""
        fajl = filedialog.askopenfilename(title="Alaprajz megnyitása", initialdir=ADAT_MAPPA,
                                          filetypes=[("Alaprajz (JSON)", "*.json")])
        if fajl:
            try:
                self.projekt_beallitasa(Projekt(alaprajz_betoltese(fajl)), None, "Új projekt: kezdheted a mérést.")
            except AlaprajzHiba as hiba:
                self.uzenet(str(hiba), hiba=True)

    def projekt_megnyitasa(self):
        """Egy elmentett projekt betöltése (JSON)."""
        fajl = filedialog.askopenfilename(title="Projekt megnyitása", filetypes=[("Projekt (JSON)", "*.json")])
        if fajl:
            try:
                projekt = projekt_betoltese(fajl)
                self.projekt_beallitasa(projekt, None, f"Projekt betöltve, {len(projekt.pontok)} mérés.")
            except AdatHiba as hiba:
                self.uzenet(str(hiba), hiba=True)

    def mentes(self, cim, kiterjesztes, muvelet):
        """Közös mentési párbeszéd: a fájlnév bekérése, majd a mentés elvégzése."""
        fajl = filedialog.asksaveasfilename(title=cim, defaultextension=kiterjesztes,
                                            filetypes=[(kiterjesztes, "*" + kiterjesztes)])
        if fajl:
            try:
                muvelet(fajl)
                self.uzenet("Elmentve: " + fajl)
            except (OSError, AdatHiba) as hiba:
                self.uzenet(f"Nem sikerült menteni: {hiba}", hiba=True)

    def projekt_mentese(self):
        """A projekt mentése JSON-fájlba."""
        self.mentes("Projekt mentése", ".json", lambda fajl: projekt_mentese(self.projekt, fajl))

    def txt_mentese(self):
        """A riport szövegének mentése TXT-fájlba."""
        def iras(fajl):
            """A riport szövegének kiírása a megadott fájlba."""
            with open(fajl, "w", encoding="utf-8") as f:
                f.write(self.riport_szoveg.get("1.0", "end"))
        self.mentes("Riport mentése", ".txt", iras)

    def png_mentese(self):
        """A hőtérkép rajzának mentése PNG-képként."""
        self.mentes("Hőtérkép mentése", ".png",
                    lambda fajl: self.terkep_abra.savefig(fajl, dpi=200, facecolor=rajz.HATTER))

    def csv_mentese(self):
        """A mérési pontok mentése CSV-fájlba."""
        self.mentes("Mérések mentése", ".csv", lambda fajl: pontok_csv_be(self.projekt.pontok, fajl))
