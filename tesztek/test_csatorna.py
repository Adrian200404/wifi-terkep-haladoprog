"""A csatorna modul tesztjei.  Futtatás:  python -m unittest discover -s tesztek"""
import unittest

from wifiterkep import csatorna as cs
from wifiterkep.adatok import Halozat
from wifiterkep.wlan_api import frekvenciabol_csatorna


def halozat(ssid, csatorna, dbm, sav=2.4, bssid=None):
    return Halozat(ssid, bssid or f"02:00:00:00:{csatorna:02x}:{abs(int(dbm)):02x}", dbm, csatorna, sav)


class AtfedesTeszt(unittest.TestCase):
    def test_24_ghz(self):
        self.assertEqual(cs.atfedes_24(6, 6), 1.0)
        self.assertEqual(cs.atfedes_24(1, 2), 0.75)
        self.assertEqual(cs.atfedes_24(1, 5), 0.0)
        self.assertEqual(cs.atfedes_24(1, 6), 0.0)
        self.assertEqual(cs.atfedes_24(6, 11), 0.0)

    def test_5_ghz_blokkok(self):
        self.assertEqual(cs.atfedes_5(36, 36), 1.0)
        self.assertEqual(cs.atfedes_5(36, 40), 0.5)
        self.assertEqual(cs.atfedes_5(36, 44), 0.25)
        self.assertEqual(cs.atfedes_5(36, 52), 0.0)
        self.assertEqual(cs.atfedes_5(100, 116), 0.0)

    def test_frekvencia_oda_vissza(self):
        for csatorna, sav in [(1, 2.4), (13, 2.4), (14, 2.4), (36, 5.0), (140, 5.0), (5, 6.0)]:
            self.assertEqual(frekvenciabol_csatorna(cs.kozepfrekvencia(csatorna, sav)), (csatorna, sav))


class ElemzesTeszt(unittest.TestCase):
    def test_mw_ben_osszegez(self):
        eredmeny = cs.csatorna_elemzes([halozat("A", 6, -70.0), halozat("B", 6, -70.0, bssid="02:11:11:11:11:11")], 2.4)
        hatos = next(e for e in eredmeny if e.csatorna == 6)
        self.assertEqual(hatos.zavarok_szama, 2)
        self.assertAlmostEqual(hatos.interferencia_dbm, -67.0, delta=0.05)

    def test_sajat_halozat_nem_zavar(self):
        eredmeny = cs.csatorna_elemzes([halozat("Sajat", 6, -40.0)], 2.4, "Sajat")
        self.assertTrue(all(e.interferencia_mw == 0 for e in eredmeny))

    def test_rejtett_halozat_ures_sajat_ssid_mellett_is_zavar(self):
        eredmeny = cs.csatorna_elemzes([halozat("", 6, -40.0)], 2.4, "")
        self.assertGreater(eredmeny[5].interferencia_mw, 0)

    def test_egy_radio_tobb_ssid_egyszer_szamit(self):
        h = [Halozat("eduroam", "fc:ec:da:17:8d:d3", -60.0, 6, 2.4),
             Halozat("vendeg", "02:ec:da:17:8d:d3", -61.0, 6, 2.4)]
        self.assertEqual([x.ssid for x in cs.zavaro_halozatok(h, 2.4)], ["eduroam"])

    def test_5_ghz_szabad_csatornat_is_jelol(self):
        eredmeny = cs.csatorna_elemzes([halozat("A", 36, -50.0, 5.0)], 5.0)
        self.assertEqual(len(eredmeny), len(cs.CSATORNAK_5))
        # A DFS nélküli 36–48 mind zavart (azonos 80 MHz-es blokk), ezért jobb az 52-es, bár DFS-es.
        ajanlas = cs.ajanlott_csatorna(eredmeny)
        self.assertEqual((ajanlas.csatorna, ajanlas.dfs), (52, True))

    def test_nem_tamogatott_sav(self):
        with self.assertRaises(ValueError):
            cs.csatorna_elemzes([], 6.0)


class AjanlasTeszt(unittest.TestCase):
    def test_a_legkevesbe_zsufolt_nem_atfedo(self):
        h = [halozat("A", 1, -50.0), halozat("B", 6, -60.0), halozat("C", 11, -85.0)]
        self.assertEqual(cs.ajanlott_csatorna(cs.csatorna_elemzes(h, 2.4)).csatorna, 11)

    def test_kis_elonyert_nem_valaszt_kozteset(self):
        h = [halozat("A", 1, -80.0), halozat("B", 6, -80.0), halozat("C", 11, -80.0)]
        self.assertIn(cs.ajanlott_csatorna(cs.csatorna_elemzes(h, 2.4)).csatorna, cs.AJANLOTT_24)

    def test_nagy_elonyert_valaszt_kozteset(self):
        # Az 1, 6 és a 11 (a 13-as miatt) is erősen zavart, a 9–10 kétszer jobb a 11-esnél.
        h = [halozat("A", 1, -40.0), halozat("B", 6, -40.0), halozat("D", 13, -40.0)]
        self.assertIn(cs.ajanlott_csatorna(cs.csatorna_elemzes(h, 2.4)).csatorna, (9, 10))

    def test_5_ghz_dfs_nelkulit_valaszt(self):
        ajanlas = cs.ajanlott_csatorna(cs.csatorna_elemzes([], 5.0))
        self.assertFalse(ajanlas.dfs)


if __name__ == "__main__":
    unittest.main()
