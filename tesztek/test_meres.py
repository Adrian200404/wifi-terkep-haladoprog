"""A mérés tesztjei, valódi, fájlba mentett netsh kimeneten (wifi nélkül is futnak).

Futtatás a wifi_terkep_v2 mappából:  python -m unittest discover -s tesztek
"""
import unittest
from pathlib import Path

from wifiterkep import meres

ADATOK = Path(__file__).parent / "adatok"
INTERFESZEK = (ADATOK / "netsh_interfaces.txt").read_text(encoding="utf-8")
HALOZATOK = (ADATOK / "netsh_networks.txt").read_text(encoding="utf-8")


class MeresTeszt(unittest.TestCase):
    def test_atvaltas(self):
        self.assertEqual(meres.szazalekbol_dbm(80), -60)
        self.assertAlmostEqual(meres.mw_bol_dbm(2 * meres.dbm_bol_mw(-70)), -67, places=0)

    def test_kapcsolat_rssi_sorbol(self):
        self.assertEqual(meres.kapcsolat_adatai(INTERFESZEK), ("nje", -66.0))

    def test_rssi_nelkul_a_szazalekbol(self):
        szoveg = "\n".join(sor for sor in INTERFESZEK.splitlines() if "Rssi" not in sor)
        self.assertEqual(meres.kapcsolat_adatai(szoveg), ("nje", -60.0))   # 80% → -60 dBm

    def test_nincs_kapcsolat(self):
        with self.assertRaises(meres.MeresiHiba):
            meres.kapcsolat_adatai(INTERFESZEK.replace(": connected", ": disconnected"))

    def test_halozatlista(self):
        halozatok = meres.halozatok_kimenetbol(HALOZATOK)
        self.assertEqual(len(halozatok), 24)
        self.assertEqual(sum(h.sav_ghz == 5.0 for h in halozatok), 7)

    def test_szimulalt_mero_atlagol(self):
        mero = meres.SzimulaltMero(lambda x, y: -60.0, [], zaj_db=2.0)
        pont = mero.pont_merese(1, 2, mintak_szama=100, varakozas=0)
        self.assertAlmostEqual(pont.dbm, -60, delta=1)
        self.assertGreater(pont.szoras, 1)


if __name__ == "__main__":
    unittest.main()
