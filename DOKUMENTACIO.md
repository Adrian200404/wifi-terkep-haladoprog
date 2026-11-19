# Wi-Fi Térkép: dokumentáció

Készítette: Dancsák Adrián Attila (RKMQ3A) · Haladó Programozás, félévi projekt

## 1. A feladat

A program arra ad választ, hol gyenge a wifi egy lakásban vagy egy iskolai
szinten, és hova kellene tenni a routert:

1. **Mér**: az alaprajzon kattintott pontokban megméri a jelerősséget.
2. **Térképez**: a mért pontokból hőtérképet készít az egész alaprajzra.
3. **Elemez**: kiszámolja a lefedettséget és a gyenge szobákat.
4. **Tervez**: fizikai modellt tanít a mérésekre, és ezzel megkeresi a legjobb routerhelyet.
5. **Csatornát ajánl** a környező hálózatok alapján.
6. **Kiértékel (gépi tanulás)**: keresztvalidációval megméri, mennyire pontosan jósol
   a modell új helyen, és összehasonlítja három egyszerűbb módszerrel.

## 2. Mit használtam és miért

| Eszköz | Mire | Miért |
|---|---|---|
| `subprocess` | a `netsh wlan` parancs futtatása | a Windows ezzel adja meg a wifi adatait, telepítés nélkül |
| szövegfeldolgozás (`partition`, `split`) | a `netsh` kimenetének „Kulcs : érték” sorai | egyszerű és érthető |
| `statistics` | átlag és szórás egy pont 5 mintájából | a jel folyamatosan ingadozik |
| `dataclasses` | mérési pont, hálózat, projekt, modell | rövid, olvasható osztályok |
| `json`, `csv` | projekt mentése, mérések exportja | ember által is olvasható fájlok |
| saját kivételek (`MeresiHiba`, `AdatHiba`, `AlaprajzHiba`) | hibakezelés | a felület üzenetet ír, nem omlik össze |
| `numpy` | a hőtérkép rácsa, sok pont egyszerre | gyors és tömör |
| `scipy.optimize.lsq_linear` | a modell betanítása | korlátos legkisebb négyzetek egy hívással |
| `random`, `numpy` | keresztvalidáció, tanulási görbe | a gépi tanulásos kiértékelés, ismételhető sorsolással (`mag`) |
| `matplotlib` | hőtérkép, oszlopdiagram | beágyazható a tkinter ablakba |
| `customtkinter` | a felület | a tanult tkinterre épül, modern kinézettel |
| `threading` + `queue` | mérés a háttérben | a mérés 5 s, közben ne fagyjon le az ablak |
| `unittest` | tesztek | beépített, bizonyítja a számítások helyességét |

## 3. Algoritmusok

Az alap algoritmus a **Motley–Keenan-féle többfalas terjedési modell**
(multi-wall model): a log-távolságos útcsillapítási modell (log-distance path
loss) kiegészítve a falak csillapításával.

| Feladat | Módszer | Hol a kódban |
|---|---|---|
| Jelterjedés | Motley–Keenan többfalas modell | `modell.Modell.jel()` |
| A modell betanítása | korlátos lineáris legkisebb négyzetek módszere | `modell.illesztes()` |
| Routerhely becslése | rácskeresés (grid search) | `modell.router_becslese()` |
| Routerjavaslat | kimerítő keresés a jelölt helyeken, a lefedettség maximalizálása | `modell.routerjavaslat()` |
| Hőtérkép | inverz távolsággal súlyozás (IDW, Shepard-módszer) vagy a modell | `terkep.idw()`, `Modell.jel()` |
| Falszámlálás | szakaszmetszés vektoriális szorzattal | `alaprajz.szakaszok_metszik()` |
| Csatornaelemzés | átfedéssel súlyozott zavar-összegzés mW-ban | `csatorna.zavar_csatornankent()` |
| Kiértékelés (gépi tanulás) | leave-one-out keresztvalidáció; RMSE, MAE, R²; 4 módszer összehasonlítása | `ertekeles.osszehasonlitas()` |

### 3.1 Mérés (`meres.py`)

A `netsh wlan show interfaces` kimenetének minden sorát az első kettőspontnál
vágjuk ketté (`sor.partition(":")`), mert az értékben is lehet kettőspont (a
BSSID-ben). A jelerősség az `Rssi` sorból jön dBm-ben; ha nincs ilyen sor, a
százalékos `Signal` sorból: `dBm = % / 2 − 100`. Ezen a gépen mérve a 80% átváltva
−60 dBm lenne, a valódi Rssi viszont −66 dBm, ezért az Rssi az elsődleges.

Egy ponton 5 mintát veszünk 1 másodpercenként, és átlagot és szórást számolunk.
A `Mero` alaposztálynak két leszármazottja van: a `ValodiMero` a netsh-t
használja, a `SzimulaltMero` a demóban a modellből számol, zajjal.

### 3.2 A terjedési modell (`modell.py`)

```
jel(d, k) = A − 10 · n · log10(d) − L · k
```

| Jel | Jelentés | Megengedett tartomány |
|---|---|---|
| A | a jel 1 méterre a routertől (dBm) | −90 … 0 |
| n | milyen gyorsan gyengül a jel a távolsággal | 1,5 … 6 |
| L | egy fal csillapítása (dB) | 0 … 20 |
| d | távolság a routertől (m), legalább 0,5 | |
| k | a közbeeső falak száma | |

**Betanítás.** Minden mérés egy egyenlet: `mért jel = A·1 + n·(−10·log10 d) + L·(−k)`.
Ezt mátrixosan írjuk: `y ≈ X · [A, n, L]`. A `lsq_linear` azt az [A, n, L]-t keresi
meg, amelynél a hibák négyzetösszege a legkisebb, és közben a fenti tartományban
tartja őket; korlát nélkül kevés pontnál értelmetlen eredmény jöhetne ki (pl.
negatív falcsillapítás). Ha egyik mérés sem lát falon át, L-t 5 dB-re állítjuk.

**Falszámlálás** (`alaprajz.py`). A falakat a szobák éleiből számoljuk; az egy
vonalra eső, átfedő éleket egy fallá vonjuk össze, hogy két szoba közös fala
egyszer számítson. Az ajtónyílásokat kivágjuk a falakból (`kivonas()`), mert ott a jel
fal nélkül megy át. Két szakasz akkor metszi egymást, ha mindkettő végpontjai a
másik egyenesének két különböző oldalán vannak (a vektoriális szorzatok előjele
ellentétes).

**Routerhely becslése.** Ha nincs megadva a router helye: minden 1 méteres
rácsponton betanítjuk a modellt, és az a hely nyer, ahol a legkisebb a hiba.

**Routerjavaslat.** A betanított A, n, L értékekkel minden jelölt helyre kiszámoljuk
a jelet az épület fél méteres rácspontjain, és az a hely nyer, ahol a legtöbb pont
éri el a küszöböt. A jelöltek legalább 0,3 m-re vannak a falaktól és az ajtóktól (egy pontosan
falon álló router „nem menne át” azon a falon, és ez torzítaná az eredményt).

**Próba-router („mi lenne, ha ide tenném?”).** A betanított A, n, L értékekkel a
felhasználó által lerakott bármely routerhelyre kiszámolható a várható hőtérkép és
lefedettség (`elemzes.proba_router()`). A lakás demóban a konyhába tett próba-router
86%-os lefedettséget jósol. A demóban a szimulált router is átkerül oda
(`demo.router_athelyezese()`), és a pontok újramérhetők (`demo.demo_ujramerese()`):
újramérve 87% jön ki, vagyis a modell jól jósolt. Valódi mérésnél ez csak becslés.

![A próba-router a konyhában (lakás demó)](eredmenyek/proba_router.png)

### 3.3 Hőtérkép (`terkep.py`)

**IDW:** `becslés = Σ (súly · mért érték) / Σ súly`, ahol `súly = 1 / távolság²`.
A közelebbi mérés többet számít. A program minden mérési pontra egyszer végigmegy,
és a súlyokat a rács összes cellájára egyszerre (numpy) adja hozzá.

**Fizikai modell:** a betanított modell becslése minden cellára; a falak „árnyéka”
is látszik rajta.

A **lefedettség** a küszöb (alapból −67 dBm) feletti cellák aránya, a **gyenge
szobák** azok, ahol a becsült átlagjel a küszöb alatt van.

### A kétféle hőtérkép és a kétféle mérés

A program kétféle hőtérképet rajzol; a Hőtérkép fülön lehet váltani köztük.
Mindkét kép a lakás demóból készült, a javasolt routerhellyel.

![Hőtérkép a fizikai modellel (lakás demó)](eredmenyek/hoterkep_modell.png)

![Hőtérkép IDW-vel (lakás demó)](eredmenyek/hoterkep_idw.png)

| | Fizikai modell | IDW |
|---|---|---|
| Miből számol | a betanított terjedési modellből (távolság és falak) | csak a mért pontokból |
| Mit látunk rajta | éles színváltás a falaknál, az ajtókon át befelé „sugarak” | foltok a mérések körül; a falakat nem ismeri |
| Mikor jó | ha tudjuk, hol a router: a falak mögé is jól becsül | ha nincs modell (kevés mérés, ismeretlen router), vagy sok, sűrű mérés van |
| Mit tud még | ezzel működik a routerjavaslat és a routerhely-becslés | a mérési pontokban pontosan a mért értéket mutatja |
| Átlagos hibája a lakás demón | 0,24 dB | 3,08 dB |

A lefedettség a két módszerrel kicsit eltér (a lakásban 62% és 68%), mert a
mérések között másképp becsülnek.

### Mit miért látunk a hőtérképeken

- **A kis kör a gyerekszobában (IDW).** A gyerekszoba (9,55; 4,90) pontjában
  −64,8 dBm-et mértünk, a szoba többi pontjában −76 … −84 dBm-et. Ez a pont
  pont olyan vonalban van, hogy a routertől két ajtón át (Nappali–Konyha,
  Konyha–Gyerekszoba) fal nélkül éri el a jel; a többi pontig 2–3 fal van. A
  mért érték a küszöb (−67 dBm) felett van, a szomszédai alatta. Az IDW a
  mérési pontban pontosan a mért értéket adja, és onnan távolodva gyorsan a
  többi mérés felé húz, ezért a pont köré egy kis „buborék” kerül, és a küszöb
  szaggatott vonala körbezárja. Ez az IDW jellegzetessége: minden mérés köré
  foltot rajzol (angolul *bull's-eye effect*).
- **Ugyanez a fizikai modellen sávként látszik:** az ajtókon át befelé futó
  világosabb „sugár”, mert a modell tudja, hogy azon a vonalon nincs fal.
- **Éles színváltás a falaknál (modell):** minden fal kb. 6 dB csillapítás,
  ezért a fal két oldalán ugrik a szín.
- **Átlós sávok a szobákban (modell):** a sáv határán a routerből húzott egyenes
  épp egy fal végénél vagy egy ajtó szélénél megy el; az egyik oldalán eggyel
  több falon megy át a jel. Ezért a sávok a router felől sugárirányban indulnak.
- **Világos folt a router körül:** a router közelében a legerősebb a jel; 0,5 m-en
  belül a modell nem számol kisebb távolsággal.
- **Lépcsős szélek és apró „szigetek” a falak mentén:** a hőtérkép rácsból áll
  (a hosszabbik oldalon 100 cella). Ahol egy rácspont épp a fal vonalára esik,
  a falszámlálás egy-egy cellánál eltérhet. Ezek a rajz apró hibái, nem valódi
  jelváltozások.
- **A mérőpont és a térkép színe eltérhet:** a pont a mért értéket mutatja, a
  térkép a becsültet (a modellnél a mérés a zaj miatt 1–2 dB-lel eltér).
- **IDW-n a mérésektől távol** a becslés az összes mérés átlaga felé tart, ezért
  a sarkok kevésbé szélsőségesek, mint a modellen.
- **A javasolt hely a fürdőszobában van:** a modell csak a lefedettséget nézi,
  azt nem, hogy hova szokás routert tenni (lásd a korlátokat).
- **Ha a routert máshova jelölöd, a kék folt a helyén marad.** A *Router valódi helye* mód
  nem áthelyezi a routert, hanem megmondja a programnak, hol van valójában. A mérések
  ettől nem változnak: a demóban a mérések a 303-as laborban álló routertől
  származnak, ezért az IDW ott mutat kék foltot, bárhova jelölöd a routert. A jelölés
  csak a fizikai modellt és a routerjavaslatot befolyásolja: ha az oktatási demóban a
  routert a 302-es terembe jelölöd, a modell hibája ±0,7 dB-ről ±11,7 dB-re ugrik, és
  az ablak alján megjelenik a figyelmeztetés („A modell gyengén illeszkedik…”). Olyan
  ez, mintha felmérnéd az épületet, és utána a papíron máshova rajzolnád a routert: a
  mért értékek ugyanazok maradnak. Ha azt akarod látni, mi lenne, ha máshova tennéd a routert, a *Próba-router* gombot használd.

A mérésnek is két módja van (Mérés fül, *Mérő* kapcsoló):

| | Szimulált | Valódi |
|---|---|---|
| Honnan jön a jel | a demó „igazi” modelljéből, 2 dB-es véletlen zajjal | a gép wifi-adapteréből, a `netsh wlan show interfaces` paranccsal |
| Mire jó | bemutató és tesztelés wifi nélkül; mivel a helyes válasz ismert, ellenőrizhető vele a program | valódi épület felmérése |
| Egy mérés ideje | kb. fél másodperc | kb. 5 másodperc (5 minta, köztük 1 s) |

Az iskolai szint hőtérképe a fizikai modellel és a javasolt routerhellyel (a
folyosón):

![Az oktatási szint hőtérképe](eredmenyek/hoterkep_oktatasi.png)

### 3.4 Csatornaelemzés (`csatorna.py`)

```
zavar(c) = Σ átfedés(c, cᵢ) · 10^(dBmᵢ / 10)      [mW]
```

mW-ban kell összegezni, mert a dBm logaritmikus: két −70 dBm-es jel együtt
−67 dBm. 2,4 GHz-en a csatornák 5 MHz-re vannak egymástól, de 20 MHz szélesek,
ezért `átfedés = max(0, 1 − |különbség MHz-ben| / 20)`; az ajánlás az 1, 6, 11
közül a legkevésbé zavart. 5 GHz-en csak az azonos csatorna zavar. A saját
hálózat nem számít.

![A Csatornák fül a lakás demóban](eredmenyek/csatornak_ful.png)

Minden oszlop egy csatorna, a magassága a zavar dBm-ben (alacsonyabb = jobb, a
−100 dBm azt jelenti, hogy nincs zavar). A kék oszlop az ajánlott csatorna; a 6-os
körül „hegy” van, mert ott sok hálózat sugároz, és a szomszédos csatornák is
zavarják egymást.

### 3.5 Felület (`gui.py`)

Egy customtkinter ablak négy füllel, beágyazott matplotlib rajzokkal. A mérés
háttérszálon fut; az eredményt egy `queue` sorba teszi, amit a főablak 100 ms-onként
kiolvas (a tkinter csak a saját szálából hívható). A színskála piros (gyenge) –
szürke (küszöb) – kék (erős), és a küszöb határát szaggatott vonal jelöli.

Az alaprajz tervrajzszerű (a lakás demó a Mérés fülön):

![A Mérés fül: a lakás alaprajza ajtókkal és ablakokkal](eredmenyek/meres_ful.png)

- A sötétszürke téglalapok a szobák; a bal felső sarokban a nevük és a területük.
- A vastag világos vonal a fal. A falban lévő rés az ajtó: a vékony vonal az
  ajtólap, a szaggatott negyedkör a nyitás iránya. Az ajtónyílásban a program nem
  számol falat.
- A külső falon a kék vonal az ablak (csak rajz, a számításban falnak számít).
- A körök a mérések, a színük a mért jel (kék = erős, szürke = a küszöb körül,
  narancs és piros = gyenge); a fehér négyzet a router; alul a színskála.

### 3.6 Gépi tanulás: a modell betanítása és kiértékelése (`ertekeles.py`)

**A probléma.** Felügyelt tanulás, regressziós feladat: a bemenet egy pont helye
(ebből a routertől mért távolság és a közbeeső falak száma), a kimenet a jelerősség
dBm-ben. A cél az, hogy a program a **még nem mért** pontokon is jól jósoljon, mert a
hőtérkép, a routerjavaslat és a próba-router mind ilyen jóslatokra épül.

**Az adatok forrása.** A két demó szimulált mérései: lakás (23 pont) és oktatási
szint (46 pont). A demó egy ismert „igazi” modellből számolja a jelet, és minden
mintához 2 dB-es véletlen zajt ad. Valódi mérésnél ugyanezek az adatok a `netsh`
parancsból jönnek; a kiértékelés a Riport fül gombjával valódi méréseken is lefut.

**Az adatok előkészítése.**

- Pontonként 5 minta átlaga: a zaj így kb. 2/√5 ≈ 0,9 dB-re csökken.
- Csak az épületen belüli, a falaktól legalább 0,3 m-re lévő pontok.
- Jellemzők (feature-ök) mérésenként: x₁ = −10·log₁₀(d), ahol d ≥ 0,5 m (a log₁₀(0)
  elkerülésére), és x₂ = −k, a falak száma szakaszmetszéssel (az ajtónyílás nem fal).

**A modell levezetése.** Minden mérés egy egyenlet:

```
yᵢ = A·1 + n·x₁ᵢ + L·x₂ᵢ + εᵢ        (εᵢ a mérési hiba)
```

A modell a távolságban nem lineáris (log₁₀), de a keresett **A, n, L számokban
lineáris**, ezért ez egy lineáris regresszió. Mátrixosan:

```
y = X·β + ε,    X i-edik sora: [1, x₁ᵢ, x₂ᵢ],    β = [A, n, L]
```

A tanítás a hibanégyzetösszeg minimalizálása:

```
S(β) = Σ (yᵢ − Xᵢ·β)²  =  ‖y − X·β‖²
```

A minimumban a deriváltak nullák:

```
∂S/∂β = −2·Xᵀ·(y − X·β) = 0    ⇒    XᵀX·β = Xᵀy    (normálegyenlet)
                               ⇒    β = (XᵀX)⁻¹·Xᵀy
```

Vagyis a megoldás egy 3 × 3-as lineáris egyenletrendszer: nem kell iteratív
(gradiens alapú) tanítás, a megoldás pontos és gyors. Kevés mérésnél viszont a
szabad megoldás fizikailag értelmetlen lehet (például negatív falcsillapítás), ezért
a program a **korlátos** változatot használja (`scipy.optimize.lsq_linear`): ugyanazt
az S(β)-t minimalizálja, de A ∈ [−90; 0] dBm, n ∈ [1,5; 6], L ∈ [0; 20] dB. Ha egyik
korlát sem aktív, az eredmény ugyanaz, mint a normálegyenleté.

**Az összehasonlított módszerek**, a legegyszerűbbtől:

| Módszer | Paraméterek | Mit tud |
|---|---|---|
| Átlag (alapmodell) | 0 (csak az átlag) | mindenhova ugyanazt mondja; ezt kell megverni |
| IDW (interpoláció) | 0 (nem tanul) | a közeli mérések súlyozott átlaga, nem tud a routerről és a falakról |
| Távolságmodell | A, n | log-távolságos regresszió falak nélkül |
| Többfalas modell (Motley–Keenan) | A, n, L | a program modellje: távolság és falak |

**Tanítás és tesztelés.** A tanítási hiba (a `Modell.hiba`, ±0,7 dB) nem mutatja
meg, hogyan teljesít a modell új helyen, mert azokon a pontokon is tanult. Ezért
**leave-one-out keresztvalidációt** használok: N pont esetén N kör van, minden körben
egy pontot kihagyok, a maradék N − 1-en tanítok, és a kihagyottat jósolom. Kevés
adatnál (23–46 pont) ez a legjobb: minden pont pontosan egyszer teszt, és a tanítás
mégis szinte minden adatot felhasznál. Egy 80/20-as felosztásnál csak 5–9 tesztpont
lenne, és az eredmény a sorsolástól függne. A routerhely a megadott hely; ha nincs
megadva, egyszer becsüljük meg az összes pontból (ez enyhe információszivárgás).

A **tanulási görbe** azt mutatja meg, hány mérés kell: véletlenszerűen kiválasztott
m pont a tanítóhalmaz, a többi a teszt; méretenként 20 sorsolás átlaga.

**Teljesítménymutatók** (ŷ a jóslat, y a mérés, ȳ a mérések átlaga):

| Mutató | Képlet | Mit jelent |
|---|---|---|
| RMSE | √( Σ(ŷ − y)² / N ) | átlagos hiba dB-ben, a nagy hibákat jobban bünteti |
| MAE | Σ abs(ŷ − y) / N | átlagos abszolút hiba dB-ben |
| R² | 1 − Σ(ŷ − y)² / Σ(y − ȳ)² | a jel ingadozásának mekkora részét magyarázza a modell (1 = mindet) |
| Lefedettség eltalálva | arány | hány pontban dönt jól arról, hogy a jel eléri-e a −67 dBm-es küszöböt |

**Eredmények** (`python ml_kiertekeles.py`, az adatok az `eredmenyek/ml_eredmenyek.csv` fájlban):

| Módszer | Lakás RMSE | MAE | R² | Eltalálva | Oktatási RMSE | MAE | R² | Eltalálva |
|---|---|---|---|---|---|---|---|---|
| Átlag (alapmodell) | 14,1 dB | 11,3 dB | −0,09 | 74% | 11,6 dB | 9,0 dB | −0,05 | 78% |
| IDW | 6,7 dB | 5,5 dB | 0,76 | 91% | 6,8 dB | 5,2 dB | 0,65 | 87% |
| Távolságmodell | 4,8 dB | 3,6 dB | 0,88 | 91% | 3,5 dB | 2,7 dB | 0,91 | 93% |
| **Többfalas modell** | **0,8 dB** | **0,5 dB** | **0,997** | **96%** | **0,8 dB** | **0,6 dB** | **0,995** | **98%** |

![A négy módszer teszthibája a két demón](eredmenyek/ml_osszehasonlitas.png)

![Jósolt és mért jel: IDW és többfalas modell](eredmenyek/ml_josolt_vs_mert.png)

![Tanulási görbe: hány mérés kell?](eredmenyek/ml_tanulasi_gorbe.png)

**Értelmezés.**

- Az **átlag** R²-e kb. 0: semmit nem magyaráz meg, ez a viszonyítási alap (a kis
  negatív érték a kihagyás miatt van).
- Az **IDW** felére csökkenti a hibát, de 6–7 dB-nél megáll: nem tudja, hol a router,
  és hol vannak a falak, ezért a két mérés közötti falat „elmossa”.
- A **távolságmodell** már a jel ingadozásának kb. 90%-át megmagyarázza (R² 0,88–0,91):
  a távolság a legfontosabb tényező. A maradék hibát a falak okozzák.
- A **többfalas modell** hibája 0,8 dB, ugyanannyi, mint a mérési zaj (≈ 0,9 dB). Ennél
  jobbat egyetlen módszer sem érhet el, mert a maradék eltérés maga a zaj. A
  lefedettségről a pontok 96–98%-ában jól dönt; a tévesek mind a küszöb közvetlen
  közelében vannak.
- A **tanulási görbe** szerint a többfalas modellnek kb. 8 mérés elég (3 paramétert kell
  megtanulnia), az IDW-nek 40 ponttal is 6,4 dB a hibája. Gyakorlati tanács: egy
  lakáshoz 15–20 mérés bőven elég, ha a modellt használjuk.
- **Őszinte korlát:** a szimulált adatok ugyanabból a modellcsaládból készültek, ezért
  a többfalas modell itt előnyben van. Valódi épületben (különböző falak, bútor,
  emberek) a hibája nagyobb lesz, ezt egy valódi méréssorozattal kell ellenőrizni; a
  Riport fül *Modellek összehasonlítása (ML)* gombja ugyanezt a kiértékelést valódi
  méréseken is elvégzi.

## 4. Tesztelés és eredmények

27 unittest (`tesztek` mappa): netsh-feldolgozás valódi, rögzített kimeneten,
falszámlálás (ajtónyílással is), modellbetanítás, a gépi tanulásos kiértékelés, routerhely-becslés, routerjavaslat, IDW,
csatornaelemzés, mentés. A felületet rejtett ablakkal végigpróbáltam, a valódi
mérés ezen a gépen kb. 5 s alatt lefut.

A demók mérései ismert „igazi” modellből készültek 2 dB-es zajjal:

| | Lakás | Oktatási szint |
|---|---|---|
| Mérési pontok | 23 | 46 |
| Igazi / betanított n | 2,8 / 2,75 | 3,0 / 3,01 |
| Igazi / betanított L | 6,0 / 5,93 dB | 5,0 / 5,15 dB |
| A modell hibája | ±0,7 dB | ±0,7 dB |
| Becsült routerhely hibája | 0,71 m | 0,50 m |
| Lefedettség most → a javasolt hellyel | 62% → 91% | 23% → 35% |
| A hőtérkép átlagos hibája: IDW / modell | 3,08 / 0,24 dB | 3,33 / 0,27 dB |

A modell itt azért ilyen pontos, mert a szimulált mérések is ugyanabból a
modellből készültek; valódi épületben a különbség kisebb lesz. A becsült
routerhely hibája az 1 méteres keresőrács miatt van.

## 5. Korlátok

- A netsh feldolgozása csak angol nyelvű Windowson van ellenőrizve.
- A Windows a jelerősséget csak néhány másodpercenként frissíti, ezért egy
  ponton a szórás gyakran 0.
- A modell egyszerűsít: minden fal egyformán csillapít, nincs emelet és bútor.
- Az ajtókat nyitott nyílásnak vesszük; egy csukott ajtó a valóságban kicsit csillapít.
- A routerjavaslat egy routerre szól; a router bárhova kerülhet (fürdőszobába is).

## 6. Bemutatás menete (kb. 8 perc)

1. Indítás (`Inditas.bat`), a lakás demó: mit jelentenek a színek.
2. Mérés kattintással; az egeret egy pont fölé víve látszik az átlag és a szórás.
3. Valódi mérés a *Valódi* mérővel, a terem wifijén.
4. Hőtérkép: *Fizikai modell* és *IDW* váltása, a küszöb csúszkája.
5. *Routerjavaslat*: a lakásban 62% → 91%.
6. *Próba-router* a konyhába: a modell 86%-ot jósol; *Demó újramérése* után 87%.
7. Csatornák: a saját hálózat a zsúfolt 6-oson van, a program a 11-est ajánlja.
8. Riport: *Modellek összehasonlítása (ML)* – a többfalas modell új helyen ±0,8 dB, az IDW ±6,7 dB.
9. Kód: `modell.py` (`illesztes`, `routerjavaslat`), utána a tesztek futtatása.

### Várható kérdések

- *Miért mW-ban összegzünk?* A dBm logaritmikus, teljesítményeket csak lineáris
  egységben lehet összeadni.
- *Miért korlátos a legkisebb négyzetek módszere?* Mert kevés pontnál a szabad
  megoldás fizikailag értelmetlen lehet (pl. negatív falcsillapítás).
- *Mi történik, ha rossz helyre jelölöm a routert?* A modell hibája megnő, és a
  program figyelmeztet („a modell gyengén illeszkedik”).
- *Hol van a gépi tanulás?* A modell betanítása lineáris regresszió (normálegyenlet,
  korlátokkal); a kiértékelés leave-one-out keresztvalidációval, négy módszer
  összehasonlításával (3.6 fejezet).
- *Miért nem 80/20-as felosztás?* 23–46 pontnál csak 5–9 tesztpont maradna; a
  leave-one-out minden pontot egyszer tesztel.
- *Mi van, ha nincs wifi?* A szimulált mérővel minden működik; a valódi mérő hibája
  üzenetként jelenik meg.

## 7. Függvények modulonként

Minden függvény elején a kódban is ott van egy rövid leírás (docstring); ez a
fejezet ugyanezt foglalja össze, a bemutatóhoz.

### `alaprajz.py` – szobák és falak

| Függvény | Mit csinál |
|---|---|
| `AlaprajzHiba` | saját kivétel: hibás vagy hiányos alaprajzfájl |
| `Szoba.benne_van(px, py)` | igaz, ha a pont a szobában van |
| `Alaprajz.szoba_neve(x, y)` | a szoba neve, amelyben a pont van (vagy `None`) |
| `Alaprajz.falak_szama(rx, ry, px, py)` | hány falat metsz a routert és a pontot összekötő szakasz; sok pontra egyszerre is |
| `Alaprajz.falhoz_kozel(x, y)` | igaz, ha a pont 0,3 m-nél közelebb van egy falhoz vagy ajtóhoz |
| `Nyilas.vegpontok()` | egy ajtó vagy ablak két végpontja a falon |
| `Alaprajz.szotar()` | az alaprajz szótárként, a mentéshez |
| `oldal(a, b, p)` | vektoriális szorzat: a P pont az A→B egyenes melyik oldalán van |
| `szakaszok_metszik(p1, p2, q1, q2)` | metszi-e egymást két szakasz |
| `pont_szakasz_tavolsag(p, a, b)` | egy pont távolsága egy szakasztól |
| `falak_szobakbol(szobak)` | a falak listája a szobák széleiből |
| `osszevonas(szakaszok)` | az átfedő szakaszok összevonása (közös fal egyszer számít) |
| `kivonas(szakaszok, lyukak)` | az ajtónyílások kivágása a falakból |
| `alaprajz_szotarbol(adat)`, `nyilas_szotarbol(adat)`, `alaprajz_betoltese(fajlnev)` | alaprajz (szobák, ajtók, ablakok) betöltése JSON-ból, ellenőrzéssel |

### `adatok.py` – adatszerkezetek és mentés

| Függvény / osztály | Mit csinál |
|---|---|
| `MeresiPont`, `Halozat`, `Projekt` | egy mérés, egy környező hálózat, egy teljes felmérés adatai |
| `projekt_mentese(projekt, fajlnev)` | a projekt mentése JSON-ba |
| `projekt_betoltese(fajlnev)` | projekt betöltése JSON-ból; hiba esetén `AdatHiba` |
| `pontok_csv_be(pontok, fajlnev)` | a mérési pontok kiírása CSV-be |

### `meres.py` – mérés

| Függvény / osztály | Mit csinál |
|---|---|
| `MeresiHiba` | saját kivétel: a mérés nem sikerült (nincs wifi, nincs kapcsolat, nem fut a parancs) |
| `szazalekbol_dbm(szazalek)` | Windows-százalék → dBm (`% / 2 − 100`) |
| `dbm_bol_mw(dbm)`, `mw_bol_dbm(mw)` | átváltás dBm és milliwatt között |
| `minosites(dbm)` | szöveges minősítés: kiváló, jó, megfelelő, gyenge, nagyon gyenge |
| `netsh_futtatasa(*parameterek)` | lefuttatja a `netsh wlan …` parancsot, visszaadja a kimenetet |
| `kulcs_ertek(sor)` | egy „Kulcs : érték” sor szétvágása |
| `kapcsolat_adatai(szoveg)` | a csatlakozott hálózat neve és jele dBm-ben |
| `halozatok_kimenetbol(szoveg)` | a látható hálózatok listája |
| `Mero.pont_merese(x, y)` | 5 minta, átlag és szórás egy ponton (közös a két mérőnek) |
| `Mero.kornyezo_halozatok()` | a környező hálózatok listája (a valódi mérő a netsh-ból, a szimulált a demó listájából) |
| `ValodiMero` | valódi mérés a netsh paranccsal |
| `SzimulaltMero` | szimulált mérés a demóhoz: a modell jele plusz véletlen zaj |

### `modell.py` – terjedési modell és routerhely

| Függvény | Mit csinál |
|---|---|
| `Modell.jel(x, y)` | a modell szerinti jel egy pontban (vagy sok pontban) |
| `illesztes(alaprajz, pontok, router)` | az A, n, L betanítása a mérésekből (korlátos legkisebb négyzetek) |
| `jelolt_helyek(alaprajz, lepes)` | lehetséges routerhelyek rácson, falaktól távol |
| `router_becslese(alaprajz, pontok)` | ismeretlen routerhely: minden jelöltre betanítás, a legkisebb hibájú nyer |
| `routerjavaslat(modell, kuszob_dbm)` | az a hely, ahol a legnagyobb terület éri el a küszöböt |
| `racspontok(alaprajz, lepes)` | az épületen belüli rácspontok |

### `terkep.py` – hőtérkép

| Függvény | Mit csinál |
|---|---|
| `racs(alaprajz)` | szabályos rács a cellák középpontjaival |
| `idw(pontok, X, Y)` | inverz távolsággal súlyozott becslés minden cellára |
| `epuleten_kivul_ures(...)` | az épületen kívüli cellák üresek (NaN) lesznek |
| `lefedettseg(terkep, kuszob_dbm)` | a küszöb feletti terület aránya |
| `szobak_atlaga(...)` | szobánként a becsült átlagjel |

### `csatorna.py` – csatornaelemzés

| Függvény | Mit csinál |
|---|---|
| `atfedes(c1, c2, sav)` | mennyire fedi át egymást két csatorna (0–1) |
| `zavar_csatornankent(halozatok, sav, sajat_ssid)` | csatornánként a többi hálózat zavara mW-ban |
| `ajanlott_csatorna(zavar, sav)` | a legkevésbé zavart csatorna (2,4 GHz-en az 1, 6, 11 közül) |

### `demo.py` és `elemzes.py`

| Függvény | Mit csinál |
|---|---|
| `demo_projekt(nev)` | bemutató projekt szimulált mérésekkel és a hozzá tartozó mérő |
| `router_athelyezese(mero, hely)`, `demo_ujramerese(projekt, mero)` | a demóban a szimulált router áthelyezése, és az összes pont újramérése az új helyről |
| `sajat_halozat(projekt)` | a saját hálózat neve (amelyiken a legtöbb mérés készült) |
| `modell_betanitasa(projekt)` | a modell betanítása, figyelmeztetéssel, ha rosszul illeszkedik |
| `elemzes(projekt, modszer, kuszob_dbm)` | minden számítás egyben; szótárat ad vissza |
| `szam(ertek)` | szám tizedesvesszővel |
| `proba_router(projekt, e, hely)` | „mi lenne, ha ide tenném?”: a betanított modell egy másik routerhellyel; hőtérkép és lefedettség |
| `riport(projekt, e, javaslat)` | a szöveges összefoglaló |

### `ertekeles.py` – gépi tanulásos kiértékelés

| Függvény | Mit csinál |
|---|---|
| `tavolsag(p, router)` | a pont távolsága a routertől (legalább 0,5 m) |
| `tavolsag_modell(pontok, router)` | lineáris regresszió falak nélkül: A és n |
| `josol(modszer, tanito, teszt, alaprajz, router)` | a tanító pontokon tanít, a teszt pontokra jósol (4 módszer) |
| `routerhely(projekt)` | a megadott routerhely, vagy ha nincs, becslés |
| `kihagyasos_josolas(projekt, modszer)` | leave-one-out keresztvalidáció: minden pont jóslata úgy, hogy azon nem tanult |
| `mutatok(mert, josolt, kuszob_dbm)` | RMSE, MAE, R², a lefedettség eltalálásának aránya |
| `osszehasonlitas(projekt, kuszob_dbm)` | mind a négy módszer kiértékelése |
| `tanulasi_gorbe(projekt, meretek, modszer)` | a teszthiba a tanítópontok számának függvényében |
| `szoveg(eredmenyek)` | az összehasonlítás szövegesen, a Riport fülhöz |

Az `ml_kiertekeles.py` szkript ezt futtatja le mindkét demóra, és elmenti az ábrákat.

### `gui.py` és `gui_rajz.py` – felület

| Függvények | Mit csinálnak |
|---|---|
| `App` (a főablak osztálya): `__init__`, `felso_sav`, `uj_vaszon`, `meres_ful`, `terkep_ful`, `csatorna_ful`, `riport_ful` | az ablak és a négy fül felépítése |
| `uzenet` | üzenet az ablak alján (a hiba narancssárgán) |
| `projekt_valtozott`, `frissites` | mindent újraszámol (`elemzes`), és minden fület újrarajzol |
| `meres_rajz`, `terkep_rajz`, `csatorna_rajz`, `riport_frissites` | a fülek rajzai és szövegei |
| `kattintas`, `eger_mozgas`, `kuszob_valtozott`, `routerjavaslat`, `utolso_torlese` | a felhasználó műveletei |
| `ml_osszehasonlitas` | a gépi tanulásos összehasonlítás; az eredmény a riport végére kerül |
| `proba_mod_beallitasa`, `terkep_kattintas`, `proba_torlese`, `demo_ujramerese` | a próba-router: be- és kikapcsolás, lerakás kattintással, törlés, a demó újramérése |
| `aktualis_mero`, `meres_inditasa`, `halozatok_keresese`, `sor_figyelese` | mérés és keresés háttérszálon, az eredmény átvétele a sorból |
| `projekt_beallitasa`, `demo_betoltese`, `alaprajz_megnyitasa`, `projekt_megnyitasa`, `mentes`, `projekt_mentese`, `txt_mentese`, `png_mentese`, `csv_mentese` | projektek és fájlok |
| `gui_rajz`: `norma`, `uj_rajz`, `alaprajz_rajzolasa`, `ajto_rajzolasa`, `proba_rajzolasa`, `pontok_rajzolasa`, `router_rajzolasa`, `szinskala_rajzolasa` | a matplotlib-rajzok közös részei (alaprajz ajtókkal, ablakokkal, területtel) és a színskála |

## 8. A `modell.py` sorról sorra

Ez a program legfontosabb fájlja: itt van a terjedési modell, a betanítás és a
routerjavaslat. A sorszámok a jelenlegi fájlra vonatkoznak.

### Az eleje (1–22. sor)

- **1–12.** A modul leírása, benne a képlet: `jel = A − 10 · n · log10(d) − L · k`.
- **13–17.** Importok: `math` (gyökvonás), `dataclass` (rövid osztályokhoz),
  `numpy` (tömbök), `lsq_linear` (a korlátos legkisebb négyzetek a scipy-ból).
- **19.** `MIN_TAVOLSAG = 0.5`: a távolság legalább fél méter. Nulla távolságnál a
  `log10(0)` mínusz végtelen lenne, és a router közvetlen közelében a modell
  amúgy sem pontos.
- **20–21.** A három szám (A, n, L) megengedett tartománya. Például a
  falcsillapítás nem lehet negatív (egy fal nem erősíti a jelet).
- **22.** Ha egyik mérés sem lát falon át, L nem számolható ki; ilyenkor 5 dB-t
  használunk, ami egy belső fal szokásos értéke.

### A `Modell` osztály (25–40. sor)

- **25–33.** Egy `dataclass`: a Python magától megírja hozzá a konstruktort. Egy
  betanított modell a router helye (`router`), a három szám (`a`, `n`, `l`), a
  hibája (`hiba`) és az alaprajz, amelyen a falakat számoljuk.
- **35. `jel(x, y)`:** a modell szerinti jel egy pontban.
  - **37.** A router koordinátáinak kibontása (`rx`, `ry`).
  - **38.** A távolság Pitagorasz-tétellel (`np.hypot`), legalább `MIN_TAVOLSAG`.
    Mivel `np.asarray`-t használunk, az x és y lehet egy szám, de lehet egy egész
    tömb is: így egy hívással a hőtérkép összes cellájára számol.
  - **39.** Hány fal van a router és a pont között (az `alaprajz.py` számolja).
  - **40.** Maga a képlet.

**Példa:** A = −38 dBm, n = 2,8, L = 6 dB, a pont 9 méterre van, 1 fal van közte:
`−38 − 10 · 2,8 · log10(9) − 6 · 1 = −38 − 26,7 − 6 ≈ −70,7 dBm`.

### `illesztes()`: a modell betanítása (43–71. sor)

A mérésekből kiszámolja az A, n, L értékét, ha tudjuk, hol a router.

- **52–53.** Három ismeretlen van, ezért legalább 3 mérés kell; különben hibát
  dobunk (`ValueError`), amit a felület üzenetként mutat.
- **54–56.** A mérések x, y helye és a mért jel (`mert`) numpy tömbökbe.
- **58.** Minden mérés távolsága a routertől.
- **59.** Minden méréshez a falak száma.
- **60.** Az `X` mátrix: minden mérés egy sor, három oszloppal: `1`, `−10·log10(d)`
  és `−k`. Így a képlet mátrixosan: `mért ≈ X · [A, n, L]`. Ez a lényeg: a
  modell az A, n, L-ben lineáris, ezért lineáris regresszióval betanítható.
- **62–63.** Ha van fal a mérések között, az `lsq_linear` mindhárom számot
  kiszámolja: azt az [A, n, L]-t keresi, amelynél a hibák négyzetösszege a
  legkisebb, de csak a 20–21. sor korlátain belül. Ez a **korlátos legkisebb
  négyzetek módszere**. A `.x` a megoldás, amit három változóba bontunk.
- **64–67.** Ha egyik mérés sem lát falon át, az `X` harmadik oszlopa csupa nulla,
  L nem számolható ki: csak az első két oszloppal (`X[:, :2]`) számolunk, L pedig
  az 5 dB-es alapérték.
- **69.** A betanított modell becslése minden mérési pontra (`@` = mátrixszorzás).
- **70.** A hiba (RMSE): az eltérések négyzetének átlagából gyököt vonunk. Ez
  dB-ben megmondja, átlagosan mennyire tér el a modell a mérésektől.
- **71.** Egy új `Modell` objektum az eredménnyel.

### `racspontok()` és `jelolt_helyek()` (74–90. sor)

- **74–85.** Két egymásba ágyazott `while` ciklus végigmegy az alaprajzon `lepes`
  méterenként (a cellák közepétől, ezért indul `lepes / 2`-ről), és megtartja
  azokat a pontokat, amelyek valamelyik szobában vannak.
- **88–90.** A lehetséges routerhelyek: ugyanezek a rácspontok, de csak azok,
  amelyek nincsenek 0,3 m-nél közelebb egy falhoz vagy ajtóhoz. (Egy pontosan falon álló
  routernél a falszámlálás tévesen azt mutatná, hogy a jel nem megy át azon a falon.)
  Ez egy lista-értelmezés (list comprehension): egy sorban szűr egy listát.

### `router_becslese()`: ha nem tudjuk, hol a router (93–106. sor)

Ez a **rácskeresés**.

- **99–100.** A helynek is van két ismeretlenje (x, y), ezért itt legalább 6 mérés kell.
- **101.** Még nincs legjobb jelölt.
- **102–105.** Minden lehetséges helyre betanítjuk a modellt (`illesztes`), és
  megjegyezzük azt, amelyiknek a legkisebb a hibája. Ahol a router valójában
  van, ott illeszkednek legjobban a mérések.
- **106.** A legjobb modell; benne a becsült routerhely is.

### `routerjavaslat()`: hova tegyük a routert (109–130. sor)

Ez egy **kimerítő keresés**: minden lehetséges helyet kipróbál.

- **116.** Az alaprajzot a modellből vesszük.
- **118–120.** Az értékelő pontok fél méterenként az épületen belül, külön x és
  y tömbben, hogy a `jel()` egyszerre mindegyikre számolhasson.
- **122.** Még nincs legjobb hely.
- **123.** Végigmegyünk minden lehetséges routerhelyen.
- **124.** Egy „próba” modell: ugyanaz az A, n, L (az épület tulajdonságai), csak
  a router más helyen van.
- **125.** A próba szerinti jel az összes értékelő pontban.
- **126.** A lefedettség: a `jelek >= kuszob_dbm` igaz/hamis tömb, az átlaga
  pedig az igazak aránya (pl. 0,85 = 85%).
- **127.** A pontszám egy pár: (lefedettség, átlagjel). A Python a párokat
  előbb az első elem szerint hasonlítja össze, egyenlőségnél a második szerint:
  így a lefedettség dönt, holtversenynél a nagyobb átlagjel.
- **128–129.** Ha ez jobb az eddigi legjobbnál, ez lesz az új legjobb.
- **130.** Az eredmény szótárban: a hely és a várható lefedettség.

### Ha a tanár kis módosítást kér

| Kérés | Hol | Mit kell átírni |
|---|---|---|
| A router legyen legalább fél méterre a falaktól | `alaprajz.py`, `MIN_FALTAVOLSAG` | `0.3` → `0.5` |
| Sűrűbb keresés a routerjavaslatnál | 109. sor, a `lepes=1.0` alapérték | `1.0` → `0.5` (lassabb, de pontosabb) |
| Más alapértelmezett falcsillapítás | 22. sor | `5.0` → pl. `8.0` (vastag betonfal) |
| A falcsillapítás legfeljebb 10 dB lehessen | 21. sor | `[0, 6, 20]` → `[0, 6, 10]` |
| Más kezdő küszöb a felületen | `gui.py`, a `self.kuszob.set(-67)` sor és a „Küszöb: -67 dBm” felirat | `-67` → pl. `-70` (futás közben a csúszkával is állítható) |
