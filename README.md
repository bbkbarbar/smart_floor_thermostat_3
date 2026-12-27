# Smart Floor Thermostat 3

<p align="center">
  <img src="custom_components/smart_floor_thermostat_3/brand/icon.png" alt="Smart Floor Thermostat logo" width="128">
</p>

Egyéni Home Assistant integráció padlófűtés vezérléséhez, kedvező árszabású időszak alapú túlfűtéssel (`overheat`), külső hőmérséklet-függő éjszakai/hajnali ütemezéssel, Eco- és Boost-móddal, csúszkás (`slider`) finomhangolással és külső automatizmusokból szabadon felülírható paraméterekkel.

Ez a projekt a [`smart_floor_thermostat_2`](https://github.com/bbkbarbar/smart_floor_thermostat_2) továbbfejlesztett változata (`smart_floor_thermostat_3`), amely ötvözi a két korábbi megközelítés előnyeit: a napi rutin (éjszakai csökkentés és külső hőmérséklet-függő hajnali visszaállítás) beépítve működik a termosztátban, miközben az egyedi kivételek (pl. nyaralás, ablaknyitás, vendégek) továbbra is külső automatizmusokból vezérelhetők.

## Főbb jellemzők

* **Beépített éjszakai csökkentés és kétlépcsős hajnali visszaállítás:**
  * Az **`Éjszakai csökkentés ideje`** (`time`) időpontjában az aktuális `Túlfűtés` értékét lecsökkenti az **`Éjszakai túlfűtés`** értékére (ha annál nagyobb volt).
  * A **`Visszaállítás hideg időben`** időpontjában ellenőrzi a külső hőmérséklet-szenzort: ha a hőmérséklet a beállított küszöbérték (`outdoor_temp_threshold`) alatt van, már ekkor visszaállítja a túlfűtést a **`Normál túlfűtés`** értékére. *(Ha a külső szenzor nincs megadva, elérhetetlen vagy ismeretlen, a komponens biztonsági tartalékként **0 °C**-kal számol.)*
  * A **`Visszaállítás enyhe időben`** időpontjában mindenképp visszaállítja a túlfűtést a **`Normál túlfűtés`** értékére (ha még nem történt meg).
  * A napi ütemezés időpontonként egyszer fut le, így nem írja felül a közben kézzel vagy külső automatizmussal végzett módosításokat.
* **Normál érték memória és visszaállító gomb:** A `Normál túlfűtés` csúszka tárolja az alapértéket, a `Normál túlfűtés visszaállítása` gomb pedig egyetlen hívással átmásolja az aktuális `Túlfűtés` értékébe.
* **Eco preset (`eco`):** Egyetlen kattintással a konfigurált `ECO célhőmérsékletre` (alapértelmezetten `22.0 °C`) ugrik, miközben megjegyzi a korábbi normál célhőmérsékletet. Normál (vagy Boost) módra visszaváltáskor automatikusan visszaállítja a legutóbb használt célhőmérsékletet (Home Assistant újraindítás után is).
* **Kedvező tarifa támogatás (`cheap_power_sensor`):** A termosztát **minden üzemmódban (beleértve a Boost-ot is)** csak akkor adja hozzá az aktív túlfűtési értéket a célhőmérséklethez, ha a megadott kedvező árszabású időszak jelző (`binary_sensor`) `on` állapotban van.
* **Boost preset (`boost`):** Nagyobb mértékű túlfűtés (`Boost túlfűtés`) gyors felfűtéshez, kedvező tarifa idején.
* **Effektív célhőmérséklet szenzor:** Önálló `sensor` entitás, amely valós időben mutatja a beállított célhőmérséklet és az aktuálisan aktív túlfűtés összegét.
* **Slider (csúszka) mód és testreszabható határok:** Minden túlfűtési `number` entitás csúszkaként (`slider`) jelenik meg, a minimum és maximum szélsőértékek a `config_flow`-ban állíthatók.
* **Többnyelvű támogatás (`hu` / `en`):** Minden entitásnév és beállítás a `translations/hu.json` és `translations/en.json` fájlokból érkezik.
* **Állapot-helyreállítás:** A termosztát (`climate`), a túlfűtési értékek (`number`) és az időpontok (`time`) megőrzik az állapotukat Home Assistant újraindítás után is.
* **Hiszterézis és minimális kapcsolási időköz:** Konfigurálható `cold_tolerance`, `hot_tolerance` és `min_cycle_duration` paraméterek a kazán/relé kíméléséhez.

## Működés és entitások

A komponens a következő entitásokat hozza létre (magyar nyelvi beállítás esetén):

* **`climate.<nev>`** – A fő termosztát entitás
  * Üzemmódok (`hvac_modes`): `auto`, `heat`, `off`
  * Preset módok (`preset_modes`):
    * `none` (**Normál**): kedvező tarifánál `target_temp + overheat`, egyébként `target_temp`.
    * `eco` (**Eco**): beállítja a célhőmérsékletet `eco_temp`-re, és elmenti a korábbi célhőmérsékletet visszaváltáshoz.
    * `boost` (**Boost (magasabb túlfűtés)**): kedvező tarifánál `target_temp + overheat_boost`, egyébként `target_temp`.
  * Extra attribútumok:
    * `effective_target`: az aktuálisan érvényes, számított célhőmérséklet (°C)
    * `active_overheat`: a jelenleg aktív túlfűtés mértéke (°C)
    * `cheap_power_active`: kedvező árszabású időszak aktív-e (`true`/`false`)
    * `outdoor_temperature_used`: az utoljára kiolvasott / számításnál használt külső hőmérséklet (°C)
    * `saved_target_temp`: az Eco-módba lépés előtt elmentett célhőmérséklet (°C)
* **`sensor.<nev>_effektiv_celhomerseklet`** – A pillanatnyi, túlfűtéssel korrigált célhőmérséklet (°C).
* **`number.<nev>_tulfutes`** – Az aktuálisan használt túlfűtési érték (csúszka, °C).
* **`number.<nev>_normal_tulfutes`** – A tárolt normál túlfűtési érték visszaállításhoz (csúszka, °C).
* **`number.<nev>_ejszakai_tulfutes`** – Az éjszakai csökkentett túlfűtési érték (csúszka, °C).
* **`number.<nev>_boost_tulfutes`** – A Boost módhoz használt túlfűtési érték (csúszka, °C).
* **`time.<nev>_ejszakai_csokkentes_ideje`** – Az időpont, amikor a túlfűtés éjszakai értékre csökken.
* **`time.<nev>_visszaallitas_hideg_idoben`** – A korai visszaállítási időpont, ha a külső hőmérséklet a küszöb alatt van.
* **`time.<nev>_visszaallitas_enye_idoben`** – A későbbi (általános) visszaállítási időpont.
* **`button.<nev>_normal_tulfutes_visszaallitasa`** – Azonnal visszaállítja az aktuális túlfűtést a `Normál túlfűtés` értékére, és frissíti a termosztátot és a szenzort.

## Telepítés

### HACS (egyéni repóként)
1. Nyisd meg a **HACS**-t a Home Assistantban.
2. Kattints a jobb felső sarokban a három pont menüre → **Custom repositories**.
3. Add hozzá a repót:
   * URL: `https://github.com/bbkbarbar/smart_floor_thermostat_3`
   * Kategória: `Integration`
4. Keresd meg a **Smart Floor Thermostat 3** integrációt, töltsd le, majd indítsd újra a Home Assistantot.

### Manuális telepítés
1. Töltsd le a repó tartalmát: `https://github.com/bbkbarbar/smart_floor_thermostat_3`
2. Másold a `custom_components/smart_floor_thermostat_3` mappát a Home Assistant konfigurációs könyvtárába (`/config/custom_components/`).
3. Indítsd újra a Home Assistantot.

## Beállítás

1. Lépj a **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása** menübe.
2. Keresd ki a **Smart Floor Thermostat 3** integrációt.
3. Add meg a szükséges adatokat:
   * **Termosztát neve**
   * **Belső hőmérséklet-szenzor** (`sensor`)
   * **Kazán kapcsoló** (`switch` vagy `input_boolean`)
   * **Kedvező árszabású időszak jelző** (`binary_sensor`, opcionális)
   * **Külső hőmérséklet-szenzor** (`sensor`, opcionális – hiány/hiba esetén `0 °C`-kal számol)
   * **Külső hőmérséklet küszöbérték (°C)**
   * **Éjszakai csökkentés időpontja**
   * **Visszaállítás hideg időben (küszöb alatt)**
   * **Visszaállítás enyhe időben (küszöb felett)**
   * **Alapértelmezett túlfűtés (°C)**
   * **Éjszakai csökkentett túlfűtés (°C)**
   * **Túlfűtés minimum / maximum (csúszka) (°C)**
   * **Boost túlfűtés minimum / maximum (csúszka) (°C)**
   * **cold_tolerance / hot_tolerance (°C)**
   * **Minimális kapcsolási időköz (mp)**
   * **Min / Max célhőmérséklet és lépésköz**
   * **ECO célhőmérséklet (°C)**

## Használat automatizmusokkal (kivételek, felülírás)

### Túlfűtés ideiglenes módosítása (pl. egyedi éjszakai csökkentés vagy reggeli vágás)
```yaml
action: number.set_value
target:
  entity_id: number.padlofutes_tulfutes
data:
  value: 0.3
```

### Túlfűtés visszaállítása a normál értékre
```yaml
action: button.press
target:
  entity_id: button.padlofutes_normal_tulfutes_visszaallitasa
```


## Változásnapló (Changelog)
### v3.0.0
* Új repó és domain: smart_floor_thermostat_3 (https://github.com/bbkbarbar/smart_floor_thermostat_3).

* Beépített éjszakai csökkentés (night_start, overheat_night) és kétlépcsős, külső hőmérséklet-függő hajnali visszaállítás (outdoor_sensor, outdoor_temp_threshold, restore_time_cold, restore_time_warm).

* Külső hőmérséklet-szenzor elérhetetlensége / hiánya esetén 0.0 °C fallback érték.

* Új time entitások az időpontok UI-ról történő finomhangolásához (RestoreEntity támogatással).

* Az összes number, sensor, button és time entitás neve translation_key-en keresztül translations/hu.json és translations/en.json fájlokba szervezve.