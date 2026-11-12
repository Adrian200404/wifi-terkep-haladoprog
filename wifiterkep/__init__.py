"""Wi-Fi Térkép: wifi-lefedettség mérése, térképezése és tervezése.

A csomag modulokra van bontva, és egyik modul sem függ a grafikus felülettől:
    statisztika  – mértékegység-átváltások, átlag, szórás
    alaprajz     – az alaprajz (méretek, falak, szobák) betöltése
    adatok       – adatszerkezetek, projekt mentése és betöltése
    csatorna     – csatornák, frekvenciák, csatornaelemzés
    wlan_api     – a Windows Wi-Fi könyvtárának hívása (pontos dBm értékek)
    meres        – mérés a netsh paranccsal, szimulált mérő a bemutatóhoz
    interpolacio – hőtérkép a mérési pontokból (IDW, lineáris)
    modell       – rádióterjedési modell, routerhely-becslés, elhelyezés-tervezés
    demo         – bemutató projektek szimulált mérésekkel
    elemzes      – az összes számítás összefogása a felület számára
"""

__version__ = "2.0.0"
