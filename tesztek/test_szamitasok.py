"""Az alaprajz, a modell, a hőtérkép és a csatornaelemzés tesztjei.

Futtatás a wifi_terkep_v2 mappából:  python -m unittest discover -s tesztek
"""
import unittest

import numpy as np

from wifiterkep import csatorna, modell, terkep
from wifiterkep.adatok import Halozat, MeresiPont
from wifiterkep.alaprajz import Alaprajz, Nyilas, Szoba, kivonas, osszevonas

# Két 5 × 4 m-es szoba egymás mellett, köztük egy fal az x = 5 vonalon.
KET_SZOBA = Alaprajz("teszt", 10.0, 4.0, [Szoba("A", 0, 0, 5, 4), Szoba("B", 5, 0, 5, 4)])


class AlaprajzTeszt(unittest.TestCase):
    def test_falak_szama(self):
        self.assertEqual(int(KET_SZOBA.falak_szama(1, 2, 9, 2)), 1)   # át a közös falon
        self.assertEqual(int(KET_SZOBA.falak_szama(1, 1, 4, 3)), 0)   # egy szobán belül

    def test_kozos_fal_egyszer_szamit(self):
        # Egy hosszú folyosó és fölötte két szoba: a közös fal csak egyszer számít.
        folyoso = Alaprajz("f", 10, 6, [Szoba("1", 0, 0, 5, 3), Szoba("2", 5, 0, 5, 3),
                                        Szoba("Folyosó", 0, 3, 10, 3)])
        self.assertEqual(int(folyoso.falak_szama(2, 1, 2, 5)), 1)

    def test_ajtonyilasban_nincs_fal(self):
        ajto = Nyilas(5.0, 2.0, 1.0, "fuggoleges")        # ajtó a közös falon, y = 1,5 … 2,5
        ajtos = Alaprajz("ajtos", 10.0, 4.0, KET_SZOBA.szobak, [ajto])
        self.assertEqual(int(ajtos.falak_szama(1, 2, 9, 2)), 0)    # az ajtón át
        self.assertEqual(int(ajtos.falak_szama(1, 3.5, 9, 3.5)), 1)  # a falon át

    def test_kivonas(self):
        self.assertEqual(osszevonas([(0, 5), (3, 8), (10, 12)]), [(0, 8), (10, 12)])
        self.assertEqual(kivonas([(0, 10)], [(4, 5)]), [(0, 4), (5, 10)])

    def test_szoba_neve(self):
        self.assertEqual(KET_SZOBA.szoba_neve(7, 2), "B")
        self.assertIsNone(KET_SZOBA.szoba_neve(20, 2))


class ModellTeszt(unittest.TestCase):
    def setUp(self):
        # Zaj nélküli mérések egy ismert modellből: ezt kell visszakapni.
        self.igazi = modell.Modell((2.0, 2.0), -35.0, 3.0, 5.0, 0.0, KET_SZOBA)
        helyek = [(0.7, 0.6), (3.9, 3.3), (1.2, 3.4), (4.4, 0.8), (2.8, 2.9),
                  (5.6, 0.9), (8.9, 3.1), (6.7, 3.6), (9.4, 0.7), (7.8, 2.1)]
        self.pontok = [MeresiPont(x, y, float(self.igazi.jel(x, y))) for x, y in helyek]

    def test_illesztes_visszakapja_a_szamokat(self):
        m = modell.illesztes(KET_SZOBA, self.pontok, (2.0, 2.0))
        self.assertAlmostEqual(m.a, -35.0, places=2)
        self.assertAlmostEqual(m.n, 3.0, places=2)
        self.assertAlmostEqual(m.l, 5.0, places=2)

    def test_router_becslese(self):
        m = modell.router_becslese(KET_SZOBA, self.pontok, lepes=0.5)
        self.assertLess(np.hypot(m.router[0] - 2.0, m.router[1] - 2.0), 0.6)

    def test_routerjavaslat_a_szoba_kozepere(self):
        negyzet = Alaprajz("n", 10, 10, [Szoba("A", 0, 0, 10, 10)])
        m = modell.Modell((1.0, 1.0), -30.0, 3.0, 5.0, 0.0, negyzet)
        javaslat = modell.routerjavaslat(m, -60)
        self.assertEqual(javaslat["lefedettseg"], 1.0)
        self.assertLessEqual(abs(javaslat["hely"][0] - 5), 1)
        self.assertLessEqual(abs(javaslat["hely"][1] - 5), 1)


class TerkepTeszt(unittest.TestCase):
    def test_idw_a_mert_pontban_es_felezoponton(self):
        pontok = [MeresiPont(0, 0, -40.0), MeresiPont(2, 0, -60.0)]
        X, Y = np.array([[0.0, 1.0]]), np.array([[0.0, 0.0]])
        becsles = terkep.idw(pontok, X, Y)
        self.assertAlmostEqual(becsles[0, 0], -40.0, places=3)
        self.assertAlmostEqual(becsles[0, 1], -50.0, places=3)

    def test_lefedettseg(self):
        t = np.array([[-50.0, -80.0], [np.nan, -60.0]])
        self.assertAlmostEqual(terkep.lefedettseg(t, -67), 2 / 3)


class CsatornaTeszt(unittest.TestCase):
    def test_atfedes(self):
        self.assertEqual(csatorna.atfedes(6, 6, 2.4), 1.0)
        self.assertEqual(csatorna.atfedes(1, 2, 2.4), 0.75)
        self.assertEqual(csatorna.atfedes(1, 6, 2.4), 0.0)
        self.assertEqual(csatorna.atfedes(36, 40, 5.0), 0.0)

    def test_ajanlas_es_sajat_halozat(self):
        halozatok = [Halozat("Sajat", -40, 11, 2.4), Halozat("A", -50, 1, 2.4), Halozat("B", -60, 6, 2.4)]
        zavar = csatorna.zavar_csatornankent(halozatok, 2.4, sajat_ssid="Sajat")
        self.assertEqual(zavar[11], 0.0)                 # a saját hálózat nem zavar
        self.assertEqual(csatorna.ajanlott_csatorna(zavar, 2.4), 11)


if __name__ == "__main__":
    unittest.main()
