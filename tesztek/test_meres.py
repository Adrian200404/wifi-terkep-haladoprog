"""A meres modul tesztjei valódi, fájlba mentett netsh kimeneten (wifi nélkül is futnak).

Futtatás a wifi_terkep_v2 mappából:  python -m unittest discover -s tesztek
"""
import threading
import unittest
from pathlib import Path

from wifiterkep import meres
from wifiterkep.meres import MeresiHiba, MeresMegszakitva, SzimulaltMero
from wifiterkep.wlan_api import frekvenciabol_csatorna

ADATOK = Path(__file__).parent / "adatok"
INTERFESZEK = (ADATOK / "netsh_interfaces.txt").read_text(encoding="utf-8")
HALOZATOK = (ADATOK / "netsh_networks.txt").read_text(encoding="utf-8")


class NetshFeldolgozasTeszt(unittest.TestCase):
    def test_csatlakozott_adapter(self):
        k = meres.kapcsolat_kimenetbol(INTERFESZEK)
        self.assertEqual((k.ssid, k.bssid, k.csatorna, k.sav_ghz), ("nje", "00:24:6c:b2:4a:b0", 11, 2.4))
        self.assertEqual((k.dbm, k.forras, k.sebesseg_mbps), (-66.0, "rssi", 130.0))

    def test_rssi_nelkul_szazalekbol_valt(self):
        szoveg = "\n".join(s for s in INTERFESZEK.splitlines() if "Rssi" not in s)
        k = meres.kapcsolat_kimenetbol(szoveg)
        self.assertEqual((k.dbm, k.forras), (-60.0, "szazalek"))   # 80% → -60 dBm

    def test_nincs_kapcsolat(self):
        with self.assertRaises(MeresiHiba):
            meres.kapcsolat_kimenetbol(INTERFESZEK.replace(": connected", ": disconnected"))

    def test_nincs_adapter(self):
        with self.assertRaises(MeresiHiba):
            meres.kapcsolat_kimenetbol("There is no wireless interface on the system.")

    def test_halozatlista(self):
        h = meres.halozatok_feldolgozasa(HALOZATOK)
        self.assertEqual(len(h), 24)
        self.assertEqual(sum(x.sav_ghz == 5.0 for x in h), 7)
        self.assertIn("Árvíztűrő’s iPhone", {x.ssid for x in h})   # ékezet és UTF-8 jel
        self.assertTrue(any(x.ssid == "" for x in h))                # rejtett hálózat
        nje = [x for x in h if x.ssid == "nje"]
        self.assertEqual(len(nje), 4)                                # egy SSID, négy BSSID
        self.assertEqual({x.csatorna for x in nje}, {1, 11, 100, 132})

    def test_dekodolas_regi_kodlappal(self):
        self.assertEqual(meres._dekodolas("SSID 1 : Árvíz".encode("cp852")), "SSID 1 : Árvíz")


class FrekvenciaTeszt(unittest.TestCase):
    def test_csatornak(self):
        self.assertEqual(frekvenciabol_csatorna(2412), (1, 2.4))
        self.assertEqual(frekvenciabol_csatorna(2484), (14, 2.4))
        self.assertEqual(frekvenciabol_csatorna(5500), (100, 5.0))
        self.assertEqual(frekvenciabol_csatorna(5955), (1, 6.0))
        self.assertIsNone(frekvenciabol_csatorna(900))


class MeroTeszt(unittest.TestCase):
    def test_szimulalt_atlag_es_szoras(self):
        mero = SzimulaltMero(lambda x, y: -60.0, zaj_db=2.0, mintak_szama=200, mag=42)
        pont = mero.pont_merese(3.0, 4.0)
        self.assertAlmostEqual(pont.dbm, -60.0, delta=0.5)
        self.assertAlmostEqual(pont.szoras, 2.0, delta=0.4)
        self.assertEqual((pont.x, pont.y, pont.mintak_szama), (3.0, 4.0, 200))

    def test_visszajelzes_es_leallitas(self):
        jelzesek = []
        SzimulaltMero(lambda x, y: -50.0, mintak_szama=3).pont_merese(
            0, 0, visszajelzes=lambda kesz, osszes: jelzesek.append((kesz, osszes)))
        self.assertEqual(jelzesek, [(1, 3), (2, 3), (3, 3)])
        leallitas = threading.Event()
        leallitas.set()
        with self.assertRaises(MeresMegszakitva):
            SzimulaltMero(lambda x, y: -50.0).pont_merese(0, 0, leallitas=leallitas)

    def test_roaming_csak_a_leggyakoribb_bssid(self):
        class KetApMero(SzimulaltMero):
            def minta(self, x, y):
                self.szamlalo = getattr(self, "szamlalo", 0) + 1
                k = super().minta(x, y)
                if self.szamlalo == 1:                    # az első minta egy másik AP-ról
                    k.bssid, k.dbm = "02:00:00:00:00:99", -90.0
                return k
        pont = KetApMero(lambda x, y: -50.0, zaj_db=0.0, mintak_szama=4).pont_merese(0, 0)
        self.assertEqual((pont.bssid, pont.dbm, pont.mintak_szama), ("02:00:00:00:00:01", -50.0, 3))


if __name__ == "__main__":
    unittest.main()
