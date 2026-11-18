"""A mentés, a demó és az elemzés tesztjei.

Futtatás a wifi_terkep_v2 mappából:  python -m unittest discover -s tesztek
"""
import tempfile
import unittest
from pathlib import Path

from wifiterkep import elemzes
from wifiterkep.adatok import AdatHiba, projekt_betoltese, projekt_mentese
from wifiterkep.demo import demo_projekt


class MentesTeszt(unittest.TestCase):
    def test_projekt_oda_vissza(self):
        projekt, _ = demo_projekt("lakas")
        with tempfile.TemporaryDirectory() as mappa:
            fajl = Path(mappa) / "projekt.json"
            projekt_mentese(projekt, fajl)
            betoltott = projekt_betoltese(fajl)
        self.assertEqual(betoltott.pontok, projekt.pontok)
        self.assertEqual(betoltott.router, projekt.router)
        self.assertEqual(len(betoltott.alaprajz.szobak), 6)

    def test_hibas_fajl(self):
        with self.assertRaises(AdatHiba):
            projekt_betoltese("nincs_ilyen_fajl.json")


class ElemzesTeszt(unittest.TestCase):
    def test_lakas_demo(self):
        projekt, _ = demo_projekt("lakas")
        e = elemzes.elemzes(projekt)
        self.assertAlmostEqual(e["modell"].n, 2.8, delta=0.3)     # a demó igazi n értéke 2,8
        self.assertEqual(e["ajanlas"][2.4], 11)                    # a zsúfolt 6-os helyett
        self.assertTrue(0 < e["lefedettseg"] < 1)

    def test_riport_tizedesvesszovel(self):
        projekt, _ = demo_projekt("lakas")
        szoveg = elemzes.riport(projekt, elemzes.elemzes(projekt))
        self.assertIn("Lefedettség", szoveg)
        self.assertNotIn("2.4 GHz", szoveg)
        self.assertIn("2,4 GHz", szoveg)


if __name__ == "__main__":
    unittest.main()
