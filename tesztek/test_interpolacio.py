"""Az interpolacio modul tesztjei.  Futtatás:  python -m unittest discover -s tesztek"""
import unittest

import numpy as np

from wifiterkep import interpolacio as ip
from wifiterkep.alaprajz import Alaprajz, Szoba

# Két 5 × 4 m-es szoba egymás mellett, köztük egy fal az x = 5 vonalon.
KET_SZOBA = Alaprajz("teszt", 10.0, 4.0, [Szoba("A", 0, 0, 5, 4), Szoba("B", 5, 0, 5, 4)])


class IdwTeszt(unittest.TestCase):
    def test_mert_pontban_a_mert_ertek(self):
        pontok = np.array([[0.0, 0.0], [4.0, 0.0], [0.0, 3.0]])
        ertekek = np.array([-40.0, -60.0, -70.0])
        np.testing.assert_allclose(ip.idw(pontok, ertekek, pontok), ertekek)

    def test_felezopontban_atlag(self):
        z = ip.idw([[0, 0], [2, 0]], [-40.0, -60.0], [[1, 0]])
        self.assertAlmostEqual(z[0], -50.0)

    def test_a_kozelebbi_pont_szamit_tobbet(self):
        z = ip.idw([[0, 0], [10, 0]], [-40.0, -80.0], [[2, 0]])
        self.assertLess(z[0], -40.0)
        self.assertGreater(z[0], -50.0)   # 1/4 és 1/64 súly: közel a -40-hez

    def test_ures_bemenet(self):
        with self.assertRaises(ValueError):
            ip.idw(np.empty((0, 2)), [], [[0, 0]])


class LinearisTeszt(unittest.TestCase):
    def test_sikot_pontosan_visszaad(self):
        pontok = np.array([[0, 0], [4, 0], [0, 4], [4, 4]], dtype=float)
        sik = lambda p: -40.0 - 2 * p[:, 0] - 3 * p[:, 1]
        cel = np.array([[1.0, 1.0], [2.5, 3.0]])
        np.testing.assert_allclose(ip.linearis(pontok, sik(pontok), cel), sik(cel))

    def test_burkon_kivul_a_legkozelebbi(self):
        z = ip.linearis([[0, 0], [1, 0], [0, 1]], [-40.0, -50.0, -60.0], [[-5.0, -5.0]])
        self.assertEqual(z[0], -40.0)

    def test_ket_pontnal_idw_re_valt(self):
        z = ip.linearis([[0, 0], [2, 0]], [-40.0, -60.0], [[1, 0]])
        self.assertAlmostEqual(z[0], -50.0)

    def test_egy_egyenesen_idw_re_valt(self):
        pontok = [[0, 0], [1, 1], [2, 2]]
        ertekek = [-40.0, -50.0, -60.0]
        cel = [[0.0, 2.0]]
        np.testing.assert_allclose(ip.linearis(pontok, ertekek, cel), ip.idw(pontok, ertekek, cel))


class HoterkepTeszt(unittest.TestCase):
    def setUp(self):
        self.racs = ip.racs_keszitese(10.0, 4.0, felbontas=20)
        self.pontok = np.array([[1.0, 1.0], [9.0, 3.0], [5.0, 3.5]])
        self.ertekek = np.array([-45.0, -80.0, -60.0])

    def test_racs(self):
        self.assertEqual(self.racs.alak, (8, 20))           # 0,5 m-es cellák
        self.assertEqual(self.racs.kiterjedes(), (0.0, 10.0, 4.0, 0.0))
        self.assertEqual(self.racs.pontok().shape, (160, 2))

    def test_minden_modszer_kitolti_a_racsot(self):
        modell = lambda xy: -50.0 - xy[:, 0]
        for modszer in ip.MODSZEREK:
            terkep = ip.hoterkep(self.pontok, self.ertekek, self.racs, modszer, modell)
            self.assertEqual(terkep.shape, (8, 20), modszer)
            self.assertFalse(np.isnan(terkep).any(), modszer)

    def test_hibrid_a_mert_pontokban_pontos(self):
        modell = lambda xy: -50.0 - xy[:, 0]
        z = ip.hibrid(self.pontok, self.ertekek, self.pontok, modell)
        np.testing.assert_allclose(z, self.ertekek)

    def test_epuleten_kivul_nan(self):
        egy_szoba = Alaprajz("L", 10.0, 4.0, [Szoba("A", 0, 0, 5, 4)])
        terkep = ip.hoterkep(self.pontok, self.ertekek, self.racs, "idw", alaprajz=egy_szoba)
        self.assertTrue(np.isnan(terkep[:, 10:]).all())
        self.assertFalse(np.isnan(terkep[:, :10]).any())

    def test_hibas_modszer(self):
        with self.assertRaises(ValueError):
            ip.hoterkep(self.pontok, self.ertekek, self.racs, "kubikus")
        with self.assertRaises(ValueError):
            ip.hoterkep(self.pontok, self.ertekek, self.racs, "modell")   # nincs modell


class GyengeZonaTeszt(unittest.TestCase):
    def setUp(self):
        self.racs = ip.racs_keszitese(10.0, 4.0, felbontas=20)

    def test_ket_zona_meret_szerint(self):
        terkep = np.full(self.racs.alak, -50.0)
        terkep[0:4, 0:4] = -80.0       # 2 × 2 m = 4 m² az A szobában
        terkep[6:8, 14:20] = -75.0     # 3 × 1 m = 3 m² a B szobában
        terkep[0, 19] = -90.0          # 0,25 m²: túl kicsi, elhagyjuk
        zonak = ip.gyenge_zonak(terkep, self.racs, -67.0, KET_SZOBA)
        self.assertEqual([z.terulet_m2 for z in zonak], [4.0, 3.0])
        self.assertEqual([z.szoba for z in zonak], ["A", "B"])
        self.assertEqual(zonak[0].legrosszabb_dbm, -80.0)
        self.assertEqual(zonak[1].erintett_szobak, ["B"])

    def test_ket_szobat_erinto_zona(self):
        terkep = np.full(self.racs.alak, -50.0)
        terkep[:, 8:13] = -80.0        # 2 cellaoszlop az A, 3 a B szobában
        zonak = ip.gyenge_zonak(terkep, self.racs, -67.0, KET_SZOBA)
        self.assertEqual(len(zonak), 1)
        self.assertEqual(zonak[0].erintett_szobak, ["B", "A"])

    def test_nan_cella_nem_gyenge(self):
        terkep = np.full(self.racs.alak, np.nan)
        self.assertEqual(ip.gyenge_zonak(terkep, self.racs), [])

    def test_nincs_gyenge_zona(self):
        self.assertEqual(ip.gyenge_zonak(np.full(self.racs.alak, -40.0), self.racs), [])


if __name__ == "__main__":
    unittest.main()
