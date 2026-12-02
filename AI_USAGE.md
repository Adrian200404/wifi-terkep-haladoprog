# MI-eszközök használata

A projekt nagy részét generatív MI-eszközökkel készítettem. Ez a fájl leírja,
melyik eszközt mire használtam, milyen kéréseket adtam, mit kaptam, és mit
ellenőriztünk rajta.

## Eszközök

| Eszköz | Mikor | Mire |
|---|---|---|
| ChatGPT Codex | 2026 ősz, a projekt eleje | egy első változat (nincs ebben a repóban) |
| Claude Code (Anthropic, Claude Opus modell), VS Code-ban és terminálban | 2026. 11. 04. – 11. 12. | a terv, a teljes jelenlegi kód, a tesztek, a dokumentáció és az ábrák |
| Claude Docs (claude.ai) | 2026. 11. 12. | az állapotjelentés és a használati útmutató (`dokumentacio` mappa) |

## Az első változat (Codex), és miért írtuk újra

A Codex által készített első változatot átnézettem a Claude-dal. Működött, de
több hibája volt, ezért nem javítgattuk, hanem újraterveztük:

- a csatlakozott hálózat dBm-értékét soha nem olvasta ki (a `netsh` kimenetében
  `AP BSSID` a kulcs, a kód `BSSID`-t keresett);
- 5 GHz-en csak a már foglalt csatornák közül ajánlott;
- a routerjavaslat egyszerűen a legerősebb mért pont volt, terjedési modell nélkül;
- a főablak egyetlen 580 soros osztály volt, nehezen bemutatható.

Egy részét átvettük: a Windows `wlanapi.dll` ctypes-os hívását, tisztított,
magyar nevű változatban (`wlan_api.py`); ez az egyszerűsítéskor kimaradt.

## A munka menete (Claude Code)

A munka kis adagokban ment, mindegyik végén működő, tesztelt állapottal:

| Dátum | Adag | Tartalom |
|---|---|---|
| 11. 04. | terv, 1a | a teljes terv; statisztika, alaprajz, adatok, minta alaprajzok |
| 11. 05. | 1b, 1c | mérés (`meres.py`, `wlan_api.py`), interpoláció, terjedési modell |
| 11. 07. | 1c–1d, 2a–2d, 3 | tesztek, csatornaelemzés, demó, elemzés; a felület négy oldala; dokumentáció |
| 11. 12. | | állapotjelentés, használati útmutató, ez a fájl, GitHub |
| 11. 18. | egyszerűsítés | a teljes kód átírása egyszerűbbre, a felület újratervezése |
| 11. 18. | ajtók, ablakok | tervrajzszerű alaprajz ajtókkal és ablakokkal; képek és magyarázatok a dokumentációba |
| 11. 18. | megjelenés | kézikönyv-stílusú PDF-ek, saját logó (programablak, dokumentumok) |
| 11. 18. | próba-router | „mi lenne, ha ide tenném?” funkció, a demóban újraméréssel; a „Router valódi helye” átnevezés |
| 11. 19. | gépi tanulás | keresztvalidációs kiértékelés, 4 módszer összehasonlítása, levezetés a dokumentációba; bemutató diák |

### Egyszerűsítés (2026. 11. 18.)

Az első teljes változat (kb. 2800 sor, 75 teszt) működött, de túl bonyolult lett
a bemutatáshoz és a megértéshez. Ezért megkértem a Claude-ot, hogy írja át:

- „A 2. verziót úgy kéne átírni, mintha teljesen én írtam volna: könnyű módokkal,
  nem nehéz függvényekkel, minden kommentelve, mert ez így a tanárnak sok. A GUI is
  jó legyen, felesleg ne legyen: egyszerű, bemutatható, működő app.”

Az eredmény kb. 1360 sor és 20 teszt lett. Kimaradt: a Windows wifi-könyvtár
ctypes-os hívása, a lineáris és a hibrid hőtérkép, a több routeres javaslat a mohó
algoritmussal, a mérés leállítása. Megmaradt a mérés, a hőtérkép, a fizikai modell,
a routerjavaslat és a csatornaelemzés. Az átírást is a Claude végezte; a célja az
volt, hogy a kód minden részét megértsem és el tudjam magyarázni.

Az első (Codex-es) változat mappáját ekkor töröltük, mert nem volt benne használt rész.

A GitHub-repót 2026. 11. 12-én hoztam létre; az ez előtti munka a fenti
adagokban, helyben készült, ezért az első commitok a mostani állapotot rögzítik.

## Fontosabb kérések (promptok)

A korábbi beszélgetések kéréseit összefoglalva, a későbbieket szó szerint:

- A projekt ötlete és a követelmények: wifi-jelerősség térképező asztali
  alkalmazás (Projektötletek 29. pont), legyen grafikus felülete, az algoritmus
  legyen az erőssége, és a kód legyen bemutatható; magyar függvénynevek.
- A Codex-változat értékelése, és döntés az újraírásról.
- „Folytassuk a wifi_terkep_v2 projektet az 1b adaggal.” (és hasonlóan a többi
  adagnál)
- „Tudsz nekem leírást, mi mit csinál?”
- „Csinálsz nekem egy doksit, amibe leírjuk, mi van még hátra?”
- „Mi a pontos algoritmus neve? Ami alapján megy, milyen módszer, azt kéne
  beleírni.”
- „A programot pontosan hogyan kell használni, arra is írjál egy súgót, aztán
  útmutatót a könnyebb bemutatáshoz.”
- „Csináld meg a próba-router funkciót is, és ezt is tedd bele a PDF-ekbe.”
- (A tanári követelmények bemásolása után) „Akkor csináld meg, mi hiányzik: gépi
  tanulás levezetés, megcsinálás, utána pedig egy nagyon szép, igényes, stílusos
  prezentációt.”

## Mit kaptam

- A teljes forráskódot (`wifiterkep` csomag; először kb. 2800 sor és 75 teszt,
  az egyszerűsítés után kb. 1360 sor és 20 teszt).
- A `README.md`-t, a `DOKUMENTACIO.md`-t, az állapotjelentést és a használati
  útmutatót.
- Magyarázatokat a kód működéséről és az algoritmusokról.

## Mit ellenőriztünk, és mi derült ki

Az MI által írt kódot automatikus tesztek és valódi futtatások ellenőrizték.
Ezek több hibát is kimutattak, amelyeket javítottunk:

- **Falon álló router:** a falszámlálás az érintést nem tekintette metszésnek,
  ezért a routerjavaslat mindig falra került. A képernyőkép mutatta meg, a
  jelöltek azóta legalább 0,3 m-re vannak a falaktól (teszt is ellenőrzi).
- **A mohó elhelyezés gyengesége:** egy teszt mutatta ki, hogy folyosón két
  routernél csak 76% a lefedettség; cserés javítás került bele (a több routeres
  javaslat az egyszerűsítéskor kimaradt).
- **Pontatlan dBm:** valódi mérés mutatta meg, hogy a százalékból átváltott
  érték (−60 dBm) eltér a valóditól (−66 dBm), ezért elsőként az `Rssi` sort
  használjuk.
- **Megjelenési hibák:** levágott színskála, a háttérbe olvadó pontok, falra eső
  demópontok.
- A valódi mérés a felületről is ki van próbálva ezen a gépen.

Ami nincs ellenőrizve: a dokumentációban szereplő évszámokat (Motley–Keenan
1988, Nemhauser–Wolsey–Fisher 1978) az MI emlékezetből írta; forrással még nem
ellenőriztem őket.

## Saját ellenőrzés és módosítás

- [x] A program kipróbálása kézzel, mindegyik oldal
- [x] Valódi mérés egy épületben
- [x] A fontosabb modulok átnézése és megértése (`modell.py`, `meres.py`, `terkep.py`, `ertekeles.py`)

**Mit próbáltam ki.** A programot végigpróbáltam mind a négy fülön, mindkét
demóval: mérés kattintással, a két hőtérkép váltása, a küszöb csúszkája, a
routerjavaslat, a próba-router a demó újramérésével, a csatornaelemzés, a riport és
a mentések. Otthon a *Valódi* mérővel a saját wifimen is mértem; a mérés működött.
Lefuttattam a teszteket is, mind hiba nélkül fut.

**Mit vettem észre, és mi lett belőle.** Kipróbálás közben több dolgot nem értettem,
vagy nem tetszett, ezeket jeleztem, és ezekből lettek a változtatások:

- Az első változat túl bonyolult volt ahhoz, hogy el tudjam magyarázni, ezért kértem
  az egyszerűsítést (közepes mértékben, hogy a technikai összetettség megmaradjon).
- Az alaprajz nem hasonlított egy valódi tervrajzra, ezért kértem az ajtókat és az
  ablakokat.
- Amikor a router jelölőjét máshova tettem, a kék folt a régi helyen maradt. Kiderült,
  hogy ez helyes (a mérések a valódi routertől származnak), de nem volt érthető, ezért
  bekerült a dokumentációba, és ebből lett a próba-router funkció.
- Az IDW-hőtérképen a gyerekszobában látott kis kört is megkérdeztem; a magyarázata a
  dokumentációba került.
- A tanári követelmények alapján kértem a gépi tanulásos kiértékelést és a
  prezentációt.

**Mit értek.** A `modell.py`-t sorról sorra elmagyaráztattam (ez a dokumentáció 8.
fejezete). Értem a terjedési modellt és a betanítását (`modell.py`), a mérést a netsh
paranccsal (`meres.py`), a hőtérképet és az IDW-t (`terkep.py`), és a gépi tanulásos
kiértékelést, a keresztvalidációt (`ertekeles.py`).
