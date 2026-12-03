# Összefoglalás

A projekt célja egy olyan program volt, amely méréssel és egy betanított fizikai
modellel válaszol arra, hol gyenge a wifi, és hova érdemes tenni a routert. A program
elkészült és működik: mér, hőtérképet rajzol, routerhelyet és csatornát javasol, és a
gépi tanulásos kiértékeléssel azt is megmutatja, mennyire bízhatunk a jóslataiban.

A legfontosabb eredmények a bemutató alaprajzokon:

- A betanítás visszaadja a beállított számokat: az igazi n = 2,8 helyett 2,75, az
  igazi L = 6,0 dB helyett 5,93 dB jön ki.
- A javasolt routerhellyel a lakás lefedettsége 62%-ról 91%-ra nő.
- A próba-router a konyhában 86%-ot jósol; újramérve 87% jön ki.
- Új helyen a többfalas modell átlagosan 0,8 dB-t téved, ami a mérési zaj szintje; az
  IDW 6,7 dB-t, a mérések átlaga 14,1 dB-t.
- A modellnek kb. 8 mérés elég, az IDW-nek 40 ponttal is 6,4 dB a hibája.
- 27 automatikus teszt fut hiba nélkül.

Az eredmények szimulált adatokon születtek, ezért a legfontosabb következő lépés egy
valódi épület alapos felmérése, és a modell újraértékelése ugyanezzel a
keresztvalidációval. A modell könnyen bővíthető: a falanyagonként eltérő csillapítás
csak egy új oszlop a regresszió mátrixában.

# Felhasznált források

- Haladó Programozás tananyag: Függvények, Fájlkezelés, Kivételkezelés (órai
  notebookok), valamint a Projektötletek leírása (29. pont).
- A Python dokumentációja: `dataclasses`, `subprocess`, `threading`, `queue`,
  `statistics`, `unittest` (docs.python.org).
- A NumPy dokumentációja (numpy.org).
- A SciPy dokumentációja: `scipy.optimize.lsq_linear` (docs.scipy.org).
- A Matplotlib dokumentációja (matplotlib.org).
- A CustomTkinter dokumentációja (customtkinter.tomschimansky.com).
- A Microsoft dokumentációja a `netsh wlan` parancsokról (learn.microsoft.com).
- A Motley–Keenan-féle többfalas modell és az IDW (Shepard-módszer) leírását az
  MI-eszköz adta; az eredeti szakcikkekkel még nem vetettem össze.
