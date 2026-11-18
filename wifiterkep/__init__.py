"""Wi-Fi Térkép: wifi-lefedettség mérése, hőtérképe és a router helyének tervezése.

A csomag részei:
    alaprajz  – szobák és falak, falszámlálás két pont között
    adatok    – adatszerkezetek, mentés JSON-ba és CSV-be
    meres     – mérés a netsh paranccsal, szimulált mérő a demóhoz
    modell    – terjedési modell (Motley–Keenan), routerhely, routerjavaslat
    terkep    – hőtérkép (IDW vagy modell), lefedettség, gyenge szobák
    csatorna  – csatornaelemzés
    demo      – bemutató projektek
    elemzes   – minden számítás egy helyen, szöveges riport
    gui       – a grafikus felület
"""
