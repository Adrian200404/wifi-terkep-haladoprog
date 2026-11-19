"""A gépi tanulásos kiértékelés (ertekeles.py) tesztjei.

Futtatás a wifi_terkep_v2 mappából:  python -m unittest discover -s tesztek
"""
import unittest

from wifiterkep import ertekeles
from wifiterkep.demo import demo_projekt


class MutatokTeszt(unittest.TestCase):
    def test_ismert_szamokon(self):
        mert = [-60, -70, -80]
        josolt = [-62, -70, -77]                  # hibák: -2, 0, +3
        m = ertekeles.mutatok(mert, josolt, kuszob_dbm=-67)
        self.assertAlmostEqual(m["rmse"], (13 / 3) ** 0.5)
        self.assertAlmostEqual(m["mae"], 5 / 3)
        self.assertAlmostEqual(m["r2"], 1 - 13 / 200)
        self.assertEqual(m["pontossag"], 1.0)     # mindhárom a küszöb jó oldalán


class OsszehasonlitasTeszt(unittest.TestCase):
    def setUp(self):
        self.projekt, _ = demo_projekt("lakas")

    def test_minden_pontra_van_josolat(self):
        josolt = ertekeles.kihagyasos_josolas(self.projekt, "idw")
        self.assertEqual(len(josolt), len(self.projekt.pontok))

    def test_a_tobbfalas_modell_a_legjobb(self):
        rmse = {e["modszer"]: e["rmse"] for e in ertekeles.osszehasonlitas(self.projekt)}
        self.assertLess(rmse["tobbfalas"], rmse["tavolsag"])
        self.assertLess(rmse["tavolsag"], rmse["idw"])
        self.assertLess(rmse["idw"], rmse["atlag"])
        self.assertLess(rmse["tobbfalas"], 2.0)   # a szimulált mérési zaj szintjén


if __name__ == "__main__":
    unittest.main()
