<p align="center"><img src="wifiterkep/kepek/logo.png" width="128" alt="Wi-Fi Térkép logó"></p>

# Wi-Fi Térkép

Készítette: Dancsák Adrián Attila (RKMQ3A)

Windowsos asztali alkalmazás, amely alaprajzon méri és hőtérképen mutatja a wifi
jelerősségét, megmondja, mely szobákban gyenge a jel, javaslatot tesz a router
helyére, és ajánl egy kevésbé zsúfolt csatornát.

Haladó Programozás félévi projekt. A részletes leírás a
[DOKUMENTACIO.md](DOKUMENTACIO.md), a kezelési útmutató a
[HASZNALATI_UTMUTATO.md](HASZNALATI_UTMUTATO.md) fájlban, az MI-eszközök használata az
[AI_USAGE.md](AI_USAGE.md) fájlban van.

## Telepítés

Windows és Python kell (kipróbálva: Python 3.12, Windows 11).

```
pip install -r requirements.txt
```

## Indítás

Dupla kattintás az `Inditas.bat` fájlra, vagy a `wifi_terkep_v2` mappából:

```
python main.py
```

Induláskor a **Lakás demó** töltődik be szimulált mérésekkel, így wifi nélkül is
minden kipróbálható.

## Használat röviden

1. **Mérés** fül: kattints az alaprajzra, és a program ott mér (5 minta). A
   *Szimulált* mérő a demóhoz kell, a *Valódi* a gép wifijét méri. A *Router valódi helye*
   módban a router helyét lehet megadni.
2. **Hőtérkép** fül: fizikai modell vagy IDW, állítható küszöb, *Routerjavaslat*,
   *Próba-router* („mi lenne, ha ide tenném?”).
3. **Csatornák** fül: csatornánkénti zavar és az ajánlott csatorna.
4. **Riport** fül: szöveges összefoglaló, mentés TXT, PNG és CSV formátumba.

Saját épülethez az *Alaprajz megnyitása* gombbal egy JSON-alaprajzot kell
betölteni (minta: `adatok/minta_lakas.json`). Az ajtók és az ablakok megadása nem
kötelező; az ajtónyílásokban a program nem számol falat.

## Tesztek

```
python -m unittest discover -s tesztek
```

24 teszt. A mérési tesztek a gépen rögzített, valódi `netsh` kimeneten futnak,
ezért wifi nélkül is lefutnak.

## Mappaszerkezet

```
main.py, Inditas.bat    indítás
wifiterkep/
  alaprajz.py           szobák, falak, falszámlálás két pont között
  adatok.py             adatszerkezetek, mentés JSON-ba és CSV-be
  meres.py              mérés a netsh paranccsal, szimulált mérő
  modell.py             terjedési modell, routerhely, routerjavaslat
  terkep.py             hőtérkép (IDW vagy modell), lefedettség, gyenge szobák
  csatorna.py           csatornaelemzés
  demo.py               bemutató projektek
  elemzes.py            minden számítás egy helyen, szöveges riport
  gui.py, gui_rajz.py   a grafikus felület (customtkinter + matplotlib)
adatok/                 minta alaprajzok
tesztek/                unittest tesztek és rögzített netsh kimenetek
dokumentacio/           a teljes dokumentáció, állapotjelentés, használati útmutató (Word, PDF)
eredmenyek/             a fontosabb ábrák: alaprajz, hőtérképek (modell, IDW, iskolai szint), csatornák
DOKUMENTACIO.md         részletes leírás: módszerek, algoritmusok, eredmények
HASZNALATI_UTMUTATO.md  kezelési útmutató, a képek magyarázata, bemutató-forgatókönyv
PROJEKT_ALLAPOTA.md     rövid állapotjelentés (mi kész, mi van hátra)
AI_USAGE.md             az MI-eszközök használatának leírása
```
