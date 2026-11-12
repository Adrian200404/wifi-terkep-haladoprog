"""A modell modul tesztjei.  Futtatás:  python -m unittest discover -s tesztek

A méréseket zaj nélkül, ismert paraméterekből állítjuk elő, így pontosan
ellenőrizhető, hogy az illesztés visszakapja-e őket.
"""
import unittest
from unittest import mock

import numpy as np

from wifiterkep import modell as m
from wifiterkep.alaprajz import Alaprajz, Szoba

# Két 5 × 4 m-es szoba egymás mellett, köztük egy fal az x = 5 vonalon.
KET_SZOBA = Alaprajz("teszt", 10.0, 4.0, [Szoba("A", 0, 0, 5, 4), Szoba("B", 5, 0, 5, 4)])
PONTOK = np.array([[0.7, 0.6], [3.9, 3.3], [1.2, 3.4], [4.4, 0.8], [2.8, 2.9],
                   [5.6, 0.9], [8.9, 3.1], [6.7, 3.6], [9.4, 0.7], [7.8, 2.1]])


def igazi_modell(router=(2.0, 2.0), a=-35.0, n=3.0, l=5.0, alaprajz=KET_SZOBA):
    return m.TerjedesiModell(router, a, n, l, alaprajz=alaprajz)


class BecslesTeszt(unittest.TestCase):
    def test_keplet_kezzel_szamolva(self):
        # 9 m távolság, 1 fal: -35 - 10·3·log10(9) - 5
        modell = igazi_modell((0.5, 2.0))
        self.assertAlmostEqual(modell.jel(9.5, 2.0), -40.0 - 30 * np.log10(9.0))

    def test_routernel_nincs_vegtelen(self):
        self.assertAlmostEqual(igazi_modell().jel(2.0, 2.0), -35.0 - 30 * np.log10(0.5))

    def test_jel_es_becsles_egyezik(self):
        modell = igazi_modell()
        self.assertAlmostEqual(modell.jel(7.0, 1.0), modell.becsles([(7.0, 1.0)])[0])


class IllesztesTeszt(unittest.TestCase):
    def test_visszakapja_a_parametereket(self):
        ertekek = igazi_modell().becsles(PONTOK)
        f = m.illesztes(PONTOK, ertekek, (2.0, 2.0), KET_SZOBA)
        np.testing.assert_allclose((f.a_dbm, f.n, f.l_db), (-35.0, 3.0, 5.0), atol=1e-3)
        self.assertLess(f.rmse_db, 1e-3)

    def test_korlaton_belul_marad(self):
        # A jel a távolsággal erősödik: ez fizikailag lehetetlen, n az alsó korlátra áll.
        ertekek = -80.0 + 10 * PONTOK[:, 0]
        f = m.illesztes(PONTOK, ertekek, (0.0, 2.0), KET_SZOBA)
        self.assertGreaterEqual(f.n, m.ALSO_KORLAT[1])
        self.assertLessEqual(f.n, m.FELSO_KORLAT[1])
        self.assertGreaterEqual(f.l_db, 0.0)

    def test_fal_nelkul_alapertek(self):
        pontok = PONTOK[:5]                     # mind az A szobában, mint a router is
        ertekek = igazi_modell(l=9.0).becsles(pontok)
        f = m.illesztes(pontok, ertekek, (2.0, 2.0), KET_SZOBA)
        self.assertEqual(f.l_db, m.ALAP_FAL_DB)
        self.assertAlmostEqual(f.n, 3.0, places=3)

    def test_keves_pont(self):
        with self.assertRaises(m.ModellHiba):
            m.illesztes(PONTOK[:2], [-50.0, -60.0], (2.0, 2.0))

    def test_eltero_hossz(self):
        with self.assertRaises(ValueError):
            m.illesztes(PONTOK, [-50.0, -60.0, -70.0], (2.0, 2.0))


class RouterBecslesTeszt(unittest.TestCase):
    def test_megtalalja_a_routert(self):
        router = (7.3, 1.7)
        ertekek = igazi_modell(router).becsles(PONTOK)
        f = m.router_becslese(PONTOK, ertekek, KET_SZOBA)
        self.assertLess(np.hypot(f.router[0] - router[0], f.router[1] - router[1]), 0.5)
        self.assertLess(f.rmse_db, 0.5)


class ElhelyezesTeszt(unittest.TestCase):
    def test_egy_router_a_kozepre_kerul(self):
        szoba = Alaprajz("négyzet", 10.0, 10.0, [Szoba("A", 0, 0, 10, 10)])
        terv = m.elhelyezes(szoba, igazi_modell(a=-30.0, alaprajz=szoba), kuszob_dbm=-60.0)
        self.assertEqual(terv.lefedettseg, [1.0])
        self.assertLessEqual(abs(terv.routerek[0][0] - 5.0), 1.0)
        self.assertLessEqual(abs(terv.routerek[0][1] - 5.0), 1.0)

    def test_ket_router_folyoson(self):
        folyoso = Alaprajz("folyosó", 40.0, 4.0, [Szoba("F", 0, 0, 40, 4)])
        terv = m.elhelyezes(folyoso, igazi_modell(a=-30.0, alaprajz=folyoso),
                            router_db=2, kuszob_dbm=-60.0)
        self.assertLess(terv.lefedettseg[0], 0.6)
        self.assertGreater(terv.lefedettseg[1], 0.9)
        self.assertGreater(abs(terv.routerek[0][0] - terv.routerek[1][0]), 10.0)

    def test_nulla_router(self):
        with self.assertRaises(ValueError):
            m.elhelyezes(KET_SZOBA, igazi_modell(), router_db=0)


class FalszamlalasTeszt(unittest.TestCase):
    def test_darabolva_ugyanaz(self):
        kezdo, cel = PONTOK[:5], PONTOK[5:]
        egyben = KET_SZOBA.falak_szama(kezdo[:, np.newaxis, :], cel[np.newaxis, :, :])
        with mock.patch.object(m, "_MAX_TOMBELEM", 10):
            darabolva = m.falak_szama_darabolva(KET_SZOBA, kezdo, cel)
        np.testing.assert_array_equal(darabolva, egyben)

    def test_alaprajz_nelkul_nulla(self):
        self.assertFalse(m.falak_szama_darabolva(None, PONTOK, PONTOK).any())


if __name__ == "__main__":
    unittest.main()
