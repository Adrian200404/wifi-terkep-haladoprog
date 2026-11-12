"""A demo és az elemzes modul tesztjei.  Futtatás:  python -m unittest discover -s tesztek"""
import unittest

import numpy as np

from wifiterkep import elemzes as el
from wifiterkep import modell as mod
from wifiterkep.adatok import MeresiPont
from wifiterkep.demo import DEMOK, DEMO_SSID, demo_projekt
from wifiterkep.interpolacio import epuleten_belul, tombok


class DemoTeszt(unittest.TestCase):
    def test_megismetelheto(self):
        elso, _ = demo_projekt("lakas")
        masodik, _ = demo_projekt("lakas")
        self.assertEqual([(p.x, p.y, p.dbm) for p in elso.pontok],
                         [(p.x, p.y, p.dbm) for p in masodik.pontok])

    def test_a_pontok_az_epuleten_belul_vannak(self):
        for nev in DEMOK:
            projekt, _ = demo_projekt(nev)
            xy, _ = tombok(projekt.pontok)
            self.assertGreaterEqual(len(xy), 20, nev)
            self.assertTrue(epuleten_belul(projekt.alaprajz, xy).all(), nev)

    def test_a_mero_kattintasra_is_mer(self):
        projekt, mero = demo_projekt("lakas")
        pont = mero.pont_merese(10.0, 6.0)
        self.assertEqual(pont.ssid, DEMO_SSID)
        self.assertLess(pont.dbm, -60.0)       # a router a túlsó sarokban van
        self.assertEqual(mero.kornyezo_halozatok(), projekt.halozatok)

    def test_ismeretlen_demo(self):
        with self.assertRaises(ValueError):
            demo_projekt("kastely")


class ElemzesTeszt(unittest.TestCase):
    def test_visszakapja_a_demo_modelljet(self):
        for nev, beallitas in DEMOK.items():
            modell, _ = el.modell_illesztese(demo_projekt(nev)[0])
            self.assertAlmostEqual(modell.n, beallitas.n, delta=0.3, msg=nev)
            self.assertAlmostEqual(modell.l_db, beallitas.l_db, delta=1.0, msg=nev)

    def test_becsult_routerhely(self):
        for nev, beallitas in DEMOK.items():
            modell, _ = el.modell_illesztese(demo_projekt(nev, router_ismert=False)[0])
            tav = np.hypot(modell.router[0] - beallitas.router[0], modell.router[1] - beallitas.router[1])
            self.assertLess(tav, 1.0, nev)

    def test_teljes_elemzes(self):
        projekt, _ = demo_projekt("lakas")
        e = el.teljes_elemzes(projekt)
        self.assertEqual(e.modszer, "hibrid")
        self.assertEqual(e.terkep.shape, e.racs.alak)
        self.assertTrue(0.0 <= e.lefedettseg <= 1.0)
        self.assertGreater(e.terv.lefedettseg[0], e.lefedettseg)   # a javaslat jobb a sarokban lévőnél
        self.assertEqual(set(e.ajanlasok), {2.4, 5.0})
        self.assertNotEqual(e.ajanlasok[2.4].csatorna, 6)          # a zsúfolt 6-os helyett

    def test_a_javasolt_hely_nincs_falon(self):
        for nev in DEMOK:
            projekt, _ = demo_projekt(nev)
            terv = el.teljes_elemzes(projekt, router_db=3).terv
            for x, y in terv.routerek:
                self.assertTrue(mod._faltol_tavol(projekt.alaprajz, np.array([[x, y]]))[0], (nev, x, y))

    def test_terv_kihagyhato(self):
        self.assertIsNone(el.teljes_elemzes(demo_projekt("lakas")[0], tervezessel=False).terv)

    def test_nincs_pont(self):
        projekt, _ = demo_projekt("lakas")
        projekt.pontok = []
        with self.assertRaises(el.ElemzesHiba):
            el.teljes_elemzes(projekt)

    def test_keves_pontnal_idw_re_valt(self):
        projekt, _ = demo_projekt("lakas")
        projekt.pontok = projekt.pontok[:2]
        e = el.teljes_elemzes(projekt)
        self.assertEqual(e.modszer, "idw")
        self.assertIsNone(e.modell)
        self.assertTrue(e.figyelmeztetesek)

    def test_tobb_router_pontjait_szuri(self):
        projekt, _ = demo_projekt("lakas")
        projekt.pontok.append(MeresiPont(1.0, 1.0, -90.0, bssid="02:00:00:00:00:99"))
        modell, uzenetek = el.modell_illesztese(projekt)
        self.assertIsNotNone(modell)
        self.assertTrue(any("leggyakoribb" in u for u in uzenetek))

    def test_riport_tizedesvesszovel(self):
        import re
        projekt, _ = demo_projekt("lakas", router_ismert=False)
        szoveg = el.szoveges_riport(projekt, el.teljes_elemzes(projekt))
        self.assertIsNone(re.search(r"\d\.\d", szoveg), szoveg)
        self.assertIn("2,4 GHz", szoveg)

    def test_riport(self):
        projekt, _ = demo_projekt("lakas")
        szoveg = el.szoveges_riport(projekt, el.teljes_elemzes(projekt))
        for resz in ("Minta lakás", "Lefedettség", "Terjedési modell", "Routerjavaslat", "jelenleg: 6", "DFS"):
            self.assertIn(resz, szoveg)


if __name__ == "__main__":
    unittest.main()
