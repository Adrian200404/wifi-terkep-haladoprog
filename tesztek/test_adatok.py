"""Az alaprajz és az adatok modul tesztjei.  Futtatás:  python -m unittest discover -s tesztek"""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from wifiterkep.adatok import (AdatHiba, Halozat, MeresiPont, Projekt, pontok_exportja_csv,
                               pontok_importja_csv, projekt_betoltese, projekt_mentese)
from wifiterkep.alaprajz import Alaprajz, Szoba

KET_SZOBA = Alaprajz("teszt", 10.0, 4.0, [Szoba("A", 0, 0, 5, 4), Szoba("B", 5, 0, 5, 4)])


class AlaprajzTeszt(unittest.TestCase):
    def test_kozos_fal_egyszer_szamit(self):
        self.assertEqual(int(KET_SZOBA.falak_szama((1.0, 2.0), (9.0, 2.0))), 1)

    def test_egy_szobaban_nincs_fal(self):
        self.assertEqual(int(KET_SZOBA.falak_szama((1.0, 1.0), (4.0, 3.0))), 0)

    def test_broadcast(self):
        kezdo = np.array([[1.0, 2.0], [6.0, 2.0]])
        cel = np.array([[2.0, 2.0], [9.0, 2.0], [3.0, 1.0]])
        eredmeny = KET_SZOBA.falak_szama(kezdo[:, np.newaxis, :], cel[np.newaxis, :, :])
        np.testing.assert_array_equal(eredmeny, [[0, 1, 0], [1, 0, 1]])

    def test_szoba_neve(self):
        self.assertEqual(KET_SZOBA.szoba_neve(7.0, 2.0), "B")
        self.assertIsNone(KET_SZOBA.szoba_neve(20.0, 2.0))


class MentesTeszt(unittest.TestCase):
    def setUp(self):
        mappa = tempfile.TemporaryDirectory()
        self.addCleanup(mappa.cleanup)
        self.mappa = Path(mappa.name)
        self.pontok = [MeresiPont(1.5, 2.5, -60.5, 1.2, 5, "2026-11-07T10:00:00", "Háló", "aa:bb", 6),
                       MeresiPont(3.0, 1.0, -71.0)]

    def test_projekt_oda_vissza(self):
        projekt = Projekt(KET_SZOBA, self.pontok, [Halozat("Háló", "aa:bb", -60.0, 6, 2.4)],
                          (1.0, 2.0), "Háló")
        utvonal = self.mappa / "projekt.json"
        projekt_mentese(projekt, utvonal)
        betoltott = projekt_betoltese(utvonal)
        self.assertEqual(betoltott.pontok, projekt.pontok)
        self.assertEqual(betoltott.halozatok, projekt.halozatok)
        self.assertEqual((betoltott.router, betoltott.sajat_ssid), ((1.0, 2.0), "Háló"))
        self.assertEqual([s.nev for s in betoltott.alaprajz.szobak], ["A", "B"])

    def test_csv_oda_vissza(self):
        utvonal = self.mappa / "pontok.csv"
        pontok_exportja_csv(self.pontok, utvonal)
        self.assertEqual(pontok_importja_csv(utvonal), self.pontok)

    def test_hibas_fajlok(self):
        hibas = self.mappa / "hibas.json"
        hibas.write_text("{nem json", encoding="utf-8")
        for utvonal in (hibas, self.mappa / "nincs.json"):
            with self.assertRaises(AdatHiba):
                projekt_betoltese(utvonal)


if __name__ == "__main__":
    unittest.main()
