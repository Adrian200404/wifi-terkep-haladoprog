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
4. **Riport** fül: szöveges összefoglaló, mentés TXT, PNG és CSV formátumba;
   *Modellek összehasonlítása (ML)*.

Saját épülethez az *Alaprajz megnyitása* gombbal egy JSON-alaprajzot kell
betölteni (minta: `adatok/minta_lakas.json`). Az ajtók és az ablakok megadása nem
kötelező; az ajtónyílásokban a program nem számol falat.

## Gépi tanulás

A terjedési modell betanítása lineáris regresszió (A, n, L; korlátos legkisebb
négyzetek). A kiértékelés leave-one-out keresztvalidációval négy módszert hasonlít
össze (átlag, IDW, távolságmodell, többfalas modell) RMSE, MAE, R² és a lefedettség
eltalálása alapján, és tanulási görbét is készít:

```
python ml_kiertekeles.py
```

| Új helyen (RMSE) | Lakás | Oktatási szint |
|---|---|---|
| Átlag (alapmodell) | 14,1 dB | 11,6 dB |
| IDW | 6,7 dB | 6,8 dB |
| Távolságmodell | 4,8 dB | 3,5 dB |
| **Többfalas modell** | **0,8 dB** | **0,8 dB** |

![A négy módszer teszthibája](eredmenyek/ml_osszehasonlitas.png)

Az adatok szimuláltak (2 dB zaj); a levezetés és az értelmezés a
[DOKUMENTACIO.md](DOKUMENTACIO.md) 3.6 fejezetében van.

## Tesztek

```
python -m unittest discover -s tesztek
```

27 teszt. A mérési tesztek a gépen rögzített, valódi `netsh` kimeneten futnak,
ezért wifi nélkül is lefutnak.

## Mappaszerkezet

```
main.py, Inditas.bat    indítás
ml_kiertekeles.py       a gépi tanulásos kiértékelés ábrákkal, CSV-vel
wifiterkep/
  alaprajz.py           szobák, falak, falszámlálás két pont között
  adatok.py             adatszerkezetek, mentés JSON-ba és CSV-be
  meres.py              mérés a netsh paranccsal, szimulált mérő
  modell.py             terjedési modell, routerhely, routerjavaslat
  terkep.py             hőtérkép (IDW vagy modell), lefedettség, gyenge szobák
  csatorna.py           csatornaelemzés
  demo.py               bemutató projektek
  elemzes.py            minden számítás egy helyen, szöveges riport
  ertekeles.py          gépi tanulás: keresztvalidáció, 4 módszer összehasonlítása
  gui.py, gui_rajz.py   a grafikus felület (customtkinter + matplotlib)
adatok/                 minta alaprajzok
tesztek/                unittest tesztek és rögzített netsh kimenetek
dokumentacio/           teljes dokumentáció (Word), használati útmutató (Word), prezentáció (PPTX)
eszkozok/               a Word-dokumentáció előállítója (word_dokumentacio/word_jelentes.py)
eredmenyek/             a fontosabb ábrák: alaprajz, hőtérképek, csatornák, próba-router, ML-eredmények
DOKUMENTACIO.md         részletes leírás: módszerek, algoritmusok, eredmények
HASZNALATI_UTMUTATO.md  kezelési útmutató, a képek magyarázata, bemutató-forgatókönyv
PROJEKT_ALLAPOTA.md     rövid állapotjelentés (mi kész, mi van hátra)
AI_USAGE.md             az MI-eszközök használatának leírása
```
