# Wi-Fi Térkép: dokumentáció

Készítette: Dancsák Adrián Attila (RKMQ3A) · Haladó Programozás, félévi projekt

## 1. A feladat

Otthon és iskolában is gyakori kérdés, hogy hol gyenge a wifi, és hova kellene
tenni a routert. A program erre ad választ:

1. **Mér**: az alaprajzon kattintott pontokban megméri a jelerősséget.
2. **Térképez**: a mért pontokból hőtérképet készít az egész alaprajzra.
3. **Elemez**: megkeresi a küszöb alatti (gyenge) zónákat, és megmondja, mely
   szobákat érintik.
4. **Tervez**: fizikai modellt illeszt a mérésekre, és ezzel kiszámolja, hova
   kerüljön egy vagy több router, hogy a lehető legnagyobb terület legyen lefedve.
5. **Csatornát ajánl**: a környező hálózatok alapján megmondja, melyik
   csatornán a legkisebb a zavar.

A program erőssége az algoritmikus rész. A felület csak megjeleníti, amit a
`wifiterkep` csomag kiszámol, és a csomag minden része felület nélkül is
tesztelhető.

## 2. Mit használtunk és miért

| Eszköz | Mire | Miért ezt |
|---|---|---|
| Python 3.12 | minden | ezt tanultuk; a tudományos könyvtárai kiválóak |
| `subprocess` + `re` | a `netsh wlan` parancs futtatása és feldolgozása | beépített, nem kell hozzá telepítés; a reguláris kifejezéssel a kimenet soronként feldolgozható |
| `ctypes` | a Windows `wlanapi.dll` hívása | a netsh a környező hálózatokra csak százalékot ad, a DLL viszont valódi dBm-et; a ctypes beépített, nem kell külső csomag |
| `numpy` | rácsok, távolságmátrixok, falszámlálás | vektorizált műveletekkel több ezer pontot ciklus nélkül, gyorsan lehet számolni |
| `scipy` | `lsq_linear`, `griddata`, `ndimage.label` | bevált, tesztelt algoritmusok: korlátos legkisebb négyzetek, háromszögelés, összefüggő régiók |
| `matplotlib` | hőtérkép, oszlopdiagram | beágyazható a tkinter ablakba (`FigureCanvasTkAgg`) |
| `customtkinter` | a felület | a tkinterre épül (amit tanultunk), de modern kinézetű, sötét témával |
| `threading` + `queue` | mérés és tervezés a háttérben | a mérés másodpercekig tart; enélkül az ablak lefagyna |
| `unittest` | tesztek | beépített, nem kell hozzá telepítés |
| `dataclasses` | adatszerkezetek | rövid, olvasható osztályok, automatikus összehasonlítással a tesztekhez |

**Tervezési döntések:**

- **A logika és a felület külön van.** A `wifiterkep` modulok nem importálják
  a felületet. A felület a számítást az `elemzes` modulon keresztül kéri;
  közvetlenül csak a mérést, a mentést és a háttérben futó routertervezést
  (`modell.elhelyezes`) indítja.
  Ezért a logika gyorsan, ablak nélkül tesztelhető.
- **A mérő cserélhető.** A `Mero` alaposztálynak két leszármazottja van: a
  `JelMero` valódi mérést végez, a `SzimulaltMero` modellből számol. A felület
  ugyanúgy kezeli mindkettőt (polimorfizmus).
- **Magyar nevek.** Függvények, változók és megjegyzések magyarul, hogy a kód
  a bemutatón könnyen követhető legyen.
- **Koordináták méterben**, az origó a bal felső sarokban, az y lefelé nő
  (mint a képeken).

## 3. Algoritmusok

Az alap algoritmus a **Motley–Keenan-féle többfalas terjedési modell**
(multi-wall model, 1988), amely a log-távolságos útcsillapítási modellt
(log-distance path loss) egészíti ki a falak csillapításával. A módszerek
pontos neve:

| Feladat | A módszer pontos neve | Hol a kódban |
|---|---|---|
| Jelterjedés | Motley–Keenan többfalas modell (log-distance path loss + falcsillapítás) | `modell.py` |
| Modellillesztés | korlátos lineáris legkisebb négyzetek módszere (bounded least squares, Trust Region Reflective) | `modell.illesztes()` |
| Routerhely becslése | durva–finom rácskeresés (coarse-to-fine grid search), kötegelt normálegyenletekkel | `modell.router_becslese()` |
| Router-elhelyezés | maximális lefedési feladat (maximum coverage problem) mohó algoritmussal és cserés lokális kereséssel; a mohó lépés (1 − 1/e) garanciája Nemhauser, Wolsey és Fisher (1978) tétele | `modell.elhelyezes()` |
| Hőtérkép | inverz távolsággal súlyozás (IDW, Shepard-módszer); Delaunay-háromszögelés lineáris interpolációval; hibrid: modell + a maradékok IDW-je | `interpolacio.py` |
| Gyenge zónák | összefüggő komponensek címkézése (connected-component labeling), 4-szomszédság | `interpolacio.gyenge_zonak()` |
| Falszámlálás | szakaszmetszés-teszt vektoriális szorzattal (orientációs teszt) | `alaprajz.falak_szama()` |
| Csatornaelemzés | spektrális átfedéssel súlyozott interferencia-összegzés mW-ban | `csatorna.py` |

### 3.1 A netsh kimenet feldolgozása (`meres.py`)

A `netsh wlan show interfaces` kimenete `Kulcs : érték` sorokból áll. Egy
sort ez a reguláris kifejezés bont szét:

```
^\s*(?P<kulcs>[^:]+?)\s+:\s?(?P<ertek>.*?)\s*$
```

A kulcsban nincs kettőspont, az értékben lehet (a BSSID-ben is van). A
fejlécsorra (`There is 1 interface on the system:`) nem illeszkedik, mert ott
nincs szóköz a kettőspont előtt.

A jelerősség forrása sorrendben:

1. az `Rssi` sor (pontos dBm);
2. ha az nincs (régebbi Windows), a `wlanapi.dll` értéke az aktuális BSSID-re;
3. végső esetben a százalékos `Signal` sor átváltva: `dBm = % / 2 − 100`.

Hogy miért kell ez a sorrend, azt egy mérés mutatja meg ezen a gépen: a `Signal`
80% volt, ami átváltva −60 dBm, a tényleges `Rssi` viszont −66 dBm.

**Hibatűrés:** saját `MeresiHiba` kivétel jelzi, ha nincs wifi-adapter, ha az
adapter nincs csatlakozva, ha a parancs nem fut, vagy ha időtúllépés történt.

**Kódolás:** az újabb Windows UTF-8-ban ír, a régebbi a konzol kódlapján
(magyar gépen cp852). Ezért előbb UTF-8-at próbálunk, ha az nem sikerül, a
konzol kódlapját.

### 3.2 Mérés egy ponton

Egy ponton 5 mintát veszünk 1 másodpercenként, ezekből átlagot és szórást
számolunk.

- **Leállítás:** a minták közötti várakozás `threading.Event.wait()`, ezért a
  felület Leállítás gombja azonnal hat (a `time.sleep` nem szakítható meg).
- **Roaming:** ha a gép mérés közben átkapcsol egy másik hozzáférési pontra,
  csak a leggyakoribb BSSID mintáit átlagoljuk (`collections.Counter`), különben
  két router jele keveredne.
- **Hibás minták:** egy-egy sikertelen minta nem rontja el a mérést; csak akkor
  jelzünk hibát, ha egy minta sem sikerült.

### 3.3 Hőtérkép (`interpolacio.py`)

Csak néhány tucat pontban mérünk, a térképhez viszont minden rácspontra
(a hosszabb oldal mentén 120 cella) kell érték. Négy módszer választható:

**IDW (inverz távolsággal súlyozás)**, saját numpy-megvalósítás:

```
z(c) = Σ wᵢ · zᵢ / Σ wᵢ,   wᵢ = 1 / dᵢ²
```

A közelebbi mérés többet számít; a kétszer olyan messze lévő negyed akkora
súlyt kap. Az összes rácspont és mérési pont távolságát egyetlen (M × N)
mátrixban, broadcastinggal számoljuk. A mérési pontban pontosan a mért értéket
adja vissza.

**Lineáris**: `scipy.interpolate.griddata`. A pontokat háromszögekre bontja
(Delaunay), és minden háromszögön belül síklappal becsül. A mért pontok burkán
kívül a legközelebbi mérést használja. Ha a háromszögelés nem lehetséges
(3-nál kevesebb pont, vagy mind egy egyenesen), IDW-re vált.

**Fizikai modell**: a 3.5 szerinti terjedési modell becslése minden rácspontra.

**Hibrid**: modell + a modell hibáinak (maradékainak) IDW-je. A modell adja a
fizikát, például a falak „árnyékát”, az IDW pedig a helyi eltéréseket javítja. A
mérési pontokban pontosan a mért értéket kapjuk.

Mindig dBm-ben interpolálunk, mert a jel a távolsággal logaritmikusan
gyengül, így a dBm-skálán a változás közel egyenletes. Az épületen kívüli
cellák NaN értéket kapnak, ezeket a matplotlib átlátszónak rajzolja.

### 3.4 Gyenge zónák

A küszöb alatti cellákból a `scipy.ndimage.label` összefüggő régiókat képez
(az élben szomszédos cellák egy régióba kerülnek, mint a festőprogramok
kitöltő vödrénél). Minden zónához kiszámoljuk a területet, a középpontot, a
leggyengébb jelet és az érintett szobákat, terület szerint csökkenő sorrendben.
A 0,5 m²-nél kisebb zónákat elhagyjuk, mert azok inkább interpolációs zajok.

### 3.5 Terjedési modell (`modell.py`)

A log-distance útcsillapítási modellt falcsillapítással egészítettük ki:

```
RSSI(d, k) = A − 10 · n · log10(d) − L · k
```

| Jel | Jelentés | Megengedett tartomány |
|---|---|---|
| A | a jelszint 1 m-re a routertől (dBm) | −90 … 0 |
| n | útcsillapítási kitevő (szabad térben 2, épületben 2–4) | 1,5 … 6 |
| L | egy fal csillapítása (dB) | 0 … 20 |
| d | távolság a routertől (m), legalább 0,5 | |
| k | a router és a pont közötti falak száma | |

**Illesztés ismert routerhelynél.** A modell az A, n, L paraméterekben
lineáris, ezért a mérésekből egy `X · β ≈ y` egyenletrendszer lesz: X sorai
`[1, −10·log10(d), −k]`, β = (A, n, L), y a mért dBm. A
`scipy.optimize.lsq_linear` a `‖X·β − y‖²` minimumát keresi úgy, hogy β a
fenti tartományban maradjon. Korlát nélkül kevés vagy rosszul elhelyezett
pontnál fizikailag értelmetlen eredmény jöhetne ki, például negatív
falcsillapítás. Ha egyik mérés sem lát falon át, L nem becsülhető; ilyenkor
5 dB-re rögzítjük (tipikus belső fal), és csak A-t és n-t illesztjük.

**Falszámlálás** (`alaprajz.py`). A falakat a szobák éleiből számoljuk; az egy
egyenesre eső, átfedő éleket intervallum-összevonással egy fallá vonjuk, így
két szomszédos szoba közös fala egyszer számít. Két szakasz akkor metszi
egymást, ha mindkettő végpontjai a másik egyenesének két különböző oldalán
vannak, vagyis a vektoriális szorzatok előjele ellentétes. A számítás
broadcastinggal minden (router, pont, fal) hármasra egyszerre fut. Nagy
alaprajzon ez sok memória lenne, ezért legfeljebb 2 millió elemes darabokban
számolunk.

**Ismeretlen routerhely becslése.** Ha a felhasználó nem jelöli be a routert,
rácskereséssel becsüljük meg:

1. Durva keresés 1 m-es rácson: minden jelölt helyre illesztünk, és az nyer, ahol
   a legkisebb a hibák négyzetösszege.
2. Finom keresés a legjobb hely körül ±1 m-en, 0,2 m-es lépéssel.
3. Végső illesztés a nyertes helyen az `lsq_linear`-rel.

A több száz jelöltet nem egyenként oldjuk meg: a normálegyenleteket
`(XᵀX)·β = Xᵀy` egyetlen kötegben oldjuk meg (`np.linalg.solve` egy (K, 3, 3)-as
tömbön). A kis `1e−6 · I` tag akkor is megoldhatóvá teszi, ha X egyik oszlopa
csupa nulla (például nincs fal). Ehhez legalább 6 mérés kell, mert a helynek
is van két ismeretlenje.

### 3.6 Router-elhelyezés

A cél: a terület minél nagyobb részén legyen a jel a küszöb (alapból −67 dBm)
felett.

1. Jelölt routerhelyek 1 m-es rácson, értékelő pontok 0,5 m-es rácson, mindkettő
   az épületen belül.
2. Az illesztett modellel kiszámoljuk a jelet minden jelöltre minden értékelő
   pontban: ez egy S (jelöltek × pontok) mátrix.
3. **Mohó algoritmus:** minden lépésben azt a jelöltet vesszük hozzá, amelyikkel
   a legtöbb pont kerül a küszöb fölé. Egy pontban a legerősebb router jele
   számít, egyenlőségnél a nagyobb átlagjel dönt.
4. **Cserés javítás:** minden lépés után minden routert újra elhelyezünk a
   többihez képest, amíg van javulás.

Egy routernél ez minden jelölt kipróbálása, tehát a rácson a legjobb
megoldás. Több routernél ez egy maximális lefedési feladat: erre a mohó
módszer bizonyítottan eléri az optimum legalább (1 − 1/e) ≈ 63%-át, a cserék
pedig csak javíthatnak rajta. A minden routerpárt kipróbáló keresésnél
nagyságrendekkel gyorsabb.

### 3.7 Csatornaelemzés (`csatorna.py`)

Minden lehetséges csatornára kiszámoljuk, mekkora zavaró teljesítmény éri:

```
zavar(c) = Σ átfedés(c, cᵢ) · 10^(dBmᵢ / 10)      [mW]
```

mW-ban kell összegezni, mert a dBm logaritmikus: két −70 dBm-es jel együtt
−67 dBm, nem −140.

- **2,4 GHz:** a középfrekvencia `f = 2407 + 5·n` MHz, a csatornák 20 MHz
  szélesek, ezért `átfedés = max(0, 1 − |Δf| / 20)`. Az 1 és a 2 között 0,75 az
  átfedés, az 1 és a 6 között 0. Jelöltek: 1–13 (Európa).
- **5 GHz:** a 20 MHz-es csatornák nem fedik át egymást, de a szomszéd
  sávszélességét nem ismerjük. Ezért becslést használunk: azonos csatorna 1,
  azonos 40 MHz-es blokk 0,5, azonos 80 MHz-es blokk 0,25. Jelöltek: az összes
  európai csatorna (36–64, 100–140), a szabadok is.
- **Saját hálózat:** kizárjuk, mert nem zavarja önmagát.
- **Egy rádió több hálózatnévvel:** egy router gyakran több SSID-t sugároz
  ugyanazon a rádión (ezen a gépen mérve: `eduroam` és `wifi@sztaki`); ezek
  BSSID-je csak az első bájtban tér el. Ezeket egy zavarforrásnak vesszük.
- **Ajánlás, 3 dB-es szabály:** 2,4 GHz-en az 1, 6, 11 az előnyös (a köztes
  csatorna két sávot is zavar), 5 GHz-en a nem DFS-es. Másikat csak akkor
  ajánlunk, ha azon legalább 3 dB-lel kisebb, vagyis legfeljebb feleakkora a zavar.

### 3.8 A felület (`gui/`)

- **Háttérszálak:** a tkinter csak a saját szálából hívható. A mérés és a
  routertervezés háttérszálon fut, az eredmény egy `queue.Queue` sorba kerül,
  amit a főszál 50 ms-onként kiolvas.
- **Elavult eredmények:** ha a tervezés közben a felhasználó módosít valamit,
  egy sorszám (`terv_valtozat`) alapján eldobjuk a régi eredményt.
- **Gyors frissítés:** a hőtérkép a főszálon azonnal elkészül, a lassabb
  tervezés utána érkezik. A küszöbcsúszkánál 200 ms nyugalom után számolunk
  újra.
- **Színskála:** kétpólusú, a semleges közép a küszöb. Felette kék (jó),
  alatta piros (gyenge), így egyből látszik, hol rossz a jel. A
  szivárványos és a piros–zöld skálát elkerültük, mert színtévesztéssel nem
  olvasható. A küszöb határát szaggatott vonal is jelöli, így szín nélkül is
  látszik.

## 4. Tesztelés

75 unittest, külső csomag nélkül:

| Fájl | Mit ellenőriz |
|---|---|
| `test_meres.py` | netsh-feldolgozás valódi, rögzített kimeneten (24 hozzáférési pont, rejtett és ékezetes nevű hálózat), hibák, kódolás, roaming, leállítás |
| `test_interpolacio.py` | IDW és lineáris pontosság (a síkot pontosan visszaadja), épületen kívüli cellák, gyenge zónák |
| `test_modell.py` | a modell ismert paraméterekből előállított méréseken visszakapja A-t, n-t, L-t; routerhely-becslés; elhelyezés (folyosón két router a két végre kerül) |
| `test_csatorna.py` | átfedések, mW-összegzés (két −70 dBm = −67 dBm), saját hálózat kizárása, ajánlási szabály |
| `test_elemzes.py` | demók, teljes elemzés, a javasolt hely nincs falon, riport tizedesvesszővel |
| `test_adatok.py` | falszámlálás, projekt- és CSV-mentés oda-vissza, hibás fájlok |

A felületet egy fejlesztői szkript rejtett ablakkal végigpróbálta: mérés,
leállítás, routerjelölés, módszer- és küszöbváltás, mentés, megnyitás, export.
A valódi mérés a felületről ezen a gépen működik: egy pont kb. 5 s, a
hálózatkeresés kb. 3 s.

### Eredmények a demókon

A demók mérései ismert „igazi” modellből készültek 2 dB-es zajjal, így
ellenőrizhető, hogy az algoritmusok visszakapják-e a helyes választ.

| | Lakás | Oktatási szint |
|---|---|---|
| Mérési pontok | 35 | 49 |
| Igazi n / L | 2,8 / 6,0 dB | 3,0 / 5,0 dB |
| Illesztett n / L (ismert routerhely) | 2,76 / 6,11 dB | 2,86 / 5,25 dB |
| Illesztési hiba | ±0,7 dB | ±0,7 dB |
| Becsült routerhely hibája | 0,14 m | 0,22 m |
| Lefedettség a mostani routerrel | 59% | 22% |
| Javasolt hellyel: 1 / 2 / 3 router | 85% / 100% / 100% | 32% / 60% / 79% |

A hőtérkép átlagos hibája az igazi modellhez képest:

| Módszer | Lakás | Oktatási szint |
|---|---|---|
| IDW | 2,73 dB | 3,29 dB |
| Lineáris | 1,85 dB | 2,37 dB |
| Fizikai modell | 0,18 dB | 0,21 dB |
| Hibrid | 0,34 dB | 0,33 dB |

Fontos: a modell itt azért ilyen pontos, mert a szimulált mérések is ugyanebből
a modellből készültek. Valódi épületben a különbség kisebb lesz, mert a
valóság nem pontosan követi a modellt. Ezért alapértelmezés a **hibrid**: a
modell adja a falak hatását, és a mérési pontokban mindig a mért értéket mutatja.

## 5. Fejlesztés közben talált hibák

Ezeket a tesztek vagy a képernyőképek mutatták meg, és mindegyik javítva van:

- **Falon álló router.** A falszámlálásban az érintés nem metszés, ezért egy
  pontosan falon álló jelölt jele „nem ment át” azon a falon, és az elhelyezés
  mindig falra tette a routert. Javítás: a jelöltek legalább 0,3 m-re vannak a
  falaktól (pont–szakasz távolság vetítéssel). Ezt teszt is ellenőrzi.
- **A mohó módszer gyengesége.** Egy 40 m-es folyosón az első router középre
  került, a második így csak az egyik véget fedte le (76%). A cserés javítás
  óta mindkét vég le van fedve; ezt a `test_ket_router_folyoson` ellenőrzi.
- **Csatornajelöltek 5 GHz-en.** Ha csak a foglalt csatornák közül választana,
  épp egy foglaltat ajánlana. Ezért minden európai csatorna jelölt, a szabadok is.
- **A netsh kulcsai.** A csatlakozott hálózat BSSID-je a netsh-ban `AP BSSID`
  néven szerepel, nem `BSSID`-ként; a feldolgozó mindkettőt kezeli.

## 6. Korlátok és továbbfejlesztés

- **A netsh csak angol nyelvű Windows-on van ellenőrizve.** Más nyelvű
  Windows-on a címkék eltérnek. A `wlanapi.dll` része nyelvfüggetlen;
  továbbfejlesztésként a csatlakozott hálózat adatai is onnan kérdezhetők le.
- **A szórás gyakran 0.** A Windows az Rssi értéket csak néhány másodpercenként
  frissíti, így az 1 másodperces minták sokszor ugyanazt az értéket adják.
  Hosszabb mintaköz pontosabb szórást adna, de lassabb mérést.
- **A modell egyszerűsít:** minden fal egyformán csillapít, nincs emelet,
  bútor, ember. Ezért van a hibrid módszer.
- **Nincs kizárható szoba.** A javasolt hely például fürdőszobába is eshet,
  mert a modell csak a lefedettséget nézi.
- **Több router mérése:** a modell egyetlen routert feltételez, ezért több
  hozzáférési pontnál csak a leggyakoribb BSSID méréseire illesztünk (a
  program ezt jelzi).
- **Kimaradt:** a ping-késleltetés mérése.

## 7. Bemutatás menete (kb. 8 perc)

1. **Indítás** (`python main.py`): a lakás demó betöltődik. Röviden: mit
   jelentenek a színek, a pontok és a router jele.
2. **Mérés**: kattintás egy szobára → folyamatjelző → új pont. Rámutatással
   megmutatható egy pont adata (átlag, szórás, minták száma).
3. **Valódi mérés**: a *Valódi* mérővel egy pont a terem valódi wifijén.
4. **Hőtérkép**: a négy módszer váltogatása. Az IDW „foltos”, a modell és a
   hibrid a falak árnyékát is mutatja. A küszöb csúszkája mozgatja a szaggatott
   határvonalat és a kulcsszámokat.
5. **Router-elhelyezés**: 1 → 2 router: a lefedettség 85% → 100%. Az oktatási
   demón 1 → 3 router: 32% → 79%.
6. **Csatornák**: a demóban a saját hálózat a zsúfolt 6-os csatornán van; a
   program a 11-est ajánlja. *Hálózatok keresése* a *Valódi* mérővel: a terem
   valódi hálózatai.
7. **Riport**: összefoglaló és mentés.
8. **Kód**: `modell.py` – az illesztés (`illesztes`) és az elhelyezés
   (`elhelyezes`), utána a tesztek futtatása.

### Várható kérdések

- *Miért dBm-ben interpolálunk, és miért mW-ban összegzünk?* A jel a
  távolsággal logaritmikusan gyengül, ezért a dBm-skálán egyenletesebb a
  változás. Teljesítményeket viszont csak lineáris egységben (mW) lehet
  összeadni.
- *Miért korlátos a legkisebb négyzetek módszere?* Mert kevés pontnál a szabad
  megoldás fizikailag értelmetlen lehet, például negatív falcsillapítás.
- *Miért mohó az elhelyezés, és mennyire jó?* A pontos megoldás minden
  routerkombinációt kipróbálna, ez routerenként sokszorozódik. A mohó
  módszerre bizonyított, hogy legalább az optimum 63%-át eléri, a gyakorlatban
  a cserés javítással ennél sokkal közelebb jut.
- *Mi van, ha nincs wifi?* A szimulált mérővel minden funkció működik; a
  valódi mérő hibája a felületen üzenetként jelenik meg, nem omlik össze.
