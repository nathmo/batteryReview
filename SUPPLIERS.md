# Supplier directory (phase 1 — to be vetted)

Candidate suppliers for a Swiss / EU prototyper: **publicly listed prices**,
**in-stock**, **small / one-off quantities**, **ship to EU + Switzerland**.
Prices/MOQ were spot-checked on live product pages except where flagged **VET**.

> **How to vet:** delete rows you reject, and resolve every **VET** flag (open the
> URL, confirm live price + stock + that it ships to CH). What survives becomes the
> input to phase 2 — one scraper agent per surviving supplier (see [SCRAPING.md](SCRAPING.md)).

**Customs cheat-sheet used below**
- **EU seller → EU buyer:** VAT included, no customs. **→ CH buyer:** exported VAT-free, but Swiss import VAT (8.1%) + carrier handling at the border.
- **UK seller → EU/CH:** post-Brexit import (customs + local VAT); loose cells often road-only.
- **China-direct (AliExpress):** MOQ 1, price public; EU VAT via IOSS ≤ €150 else on import; CH pays Swiss VAT + customs. Loose cells often can't air-ship, so many sellers route via **EU warehouses** (DDP road courier) — much smoother for CH/EU.

---

## 1. EU-based cell sellers

| Supplier | URL | Ships from | Products | Chemistries / form factors | Price? | MOQ | CH/EU + customs | Confidence & notes |
|---|---|---|---|---|---|---|---|---|
| Nkon | https://www.nkon.nl/en/ | Netherlands | Loose cells, chargers, some packs/BMS | Li-ion cyl (18650/21700/26650), some LiFePO4, occasional LTO | Yes | 1 | EU domestic; CH import VAT. Road courier. | High — the reference NL shop. Site blocks bots (403); **VET live stock**. |
| TheBatteryShop.eu | https://thebatteryshop.eu/li-ion-battery-cells/18650-batteries | Hungary (EU) | Loose cells | Li-ion 18650/21700 (EVE, Samsung, Molicel, Sony, Sanyo, BAK, Lishen) | Yes | 1 (€1.90–4.70 verified) | EU domestic; CH import VAT. | High — single-cell prices confirmed. |
| Batterijservice.nl | https://www.batterijservice.nl/en/rechargeable-18650-size/ | Netherlands | Loose cells | Li-ion 18650 (EVE, Samsung, Molicel) + JGNE LiFePO4 18650 | Yes | 1 (€1.19–3.49 verified) | EU domestic; CH import VAT. | High — cheapest verified entry; small LiFePO4 cylindricals too. |
| akkuteile.de | https://www.akkuteile.de/en/lithium-ionen-battery/size-18650 | Germany | Loose cells, packs, accessories | Li-ion 18650/21700 (Molicel, Samsung, Keeppower, HohmTech), LiFePO4 | Yes (VET) | 1 | EU domestic; CH import VAT. | Med-High — reputable; prices JS-rendered, **VET price display**. |
| Fogstar | https://www.fogstar.co.uk/collections/batteries | UK | Loose cylindrical cells; LiFePO4 prismatic via Fogstar Energy | Li-ion 18650/21700/20700/26650, LiFePO4 prismatic | Yes (£6.49 verified) | 1 | UK → EU/CH import. **Phasing OUT cylindricals.** | Med — **VET** stock + CH shipping of cells. |
| Swaytronic | https://www.swaytronic.ch/en/RC-battery-technology/Batteries-by-technology/LiIo-Lithium-ion/ | **Switzerland** (Niederlenz) | Loose (tabbed) cells, RC packs, chargers | Li-ion 18650/21700, LiPo, LiFePO4 | Yes (CHF 7.40–20.20 verified) | 1 | **Swiss domestic — no import hassle.** | High — best pick for a CH buyer avoiding customs. RC-oriented (often tabbed), pricier. |

## 2. China-direct (AliExpress / brand stores → EU)

| Supplier | URL | Ships from | Products | Chemistries / form factors | Price? | MOQ | CH/EU + customs | Confidence & notes |
|---|---|---|---|---|---|---|---|---|
| GTK Battery (via AliExpress) | https://www.aliexpress.com/item/1005006243590179.html | China | Loose cells | LiFePO4 pouch (30/40/60Ah), LiFePO4 prismatic, some Li-ion/LTO | Yes | 1–few | AliExpress CH/EU; IOSS ≤€150. | Med-High — own site broken, AliExpress is the channel. JS-heavy, **VET live price**. |
| LiitoKala (AliExpress flagship) | https://liitokala.aliexpress.com/ | China | Loose cells, chargers, small packs | Li-ion 18650/21700, LiFePO4 18650/26650/pouch | Yes | 1 | AliExpress CH/EU; VAT as above. | Med-High — cheap DIY-grade; capacity claims optimistic, **VET specs**. |

*Daly & JBD AliExpress stores (Section 6) are also China-direct channels shipping to EU.*

## 3. Chemistry specialists — LFP (LiFePO4)

| Supplier | URL | Ships from | Products | Chemistries / form factors | Price? | MOQ | CH/EU + customs | Confidence & notes |
|---|---|---|---|---|---|---|---|---|
| Gobel Power | https://www.gobelpower.com/eu-stock-lithium-battery-solution_t53 | China + **EU (DE) warehouse** | LiFePO4 prismatic cells, DIY kits, rack packs, BMS | LiFePO4 prismatic (EVE 280/314/628Ah, CALB, CATL, Headway) | Yes | 1 (EVE 280Ah ~$74/cell) | Ships from EU; **prices in CHF** — CH-friendly, DDP. | High — CHF pricing + single-cell listings; best-fit LFP for CH/EU. |
| EEL Battery | https://www.eelbattery.com/EU-Stock-c152889/ | China + **EU warehouse** | LiFePO4 cells, box kits, packs, BMS, busbars | LiFePO4 prismatic (EVE/CATL/CALB 280–628Ah) | Yes (€269–3,699) | cells in **4-piece sets**; kits single | EU warehouse, "free ship & tax" in EU; CH import. | High — good for small DIY-pack qty, not MOQ 1 on bare cells. |
| Docan Power | https://www.docanpower.com/eu-stock | China + **EU warehouse** | LiFePO4 prismatic cells, kits, packs | LiFePO4 prismatic (EVE LF280K, CATL 302/314Ah, 320/330Ah) | Yes (VET) | **4 pcs**, ships 1–3 days EU | EU warehouse road; CH import. | Med-High — **VET live per-cell price** (add-to-cart). |
| GWL / Power | https://shop.gwl.eu/Winston-LiFeYPO4-Cells/ | Czech Republic (EU) | LiFeYPO4 cells, chargers, BMS, packs | LiFeYPO4 / LiFePO4 (Winston/Thundersky 40Ah–10,000Ah) + small cells | Yes (400Ah ~$533) | 1 | EU domestic (CZ); CH import VAT. | High — official EU Winston distributor; premium but true single-cell. |
| Fogstar Energy | https://www.fogstar.co.uk/collections/lifepo4 | UK | LiFePO4 prismatic cells, Seplos kits | LiFePO4 prismatic (large-format) | Yes (VET) | small qty | UK → EU/CH import; heavy cells road/freight. | Low-Med — page rendered empty on fetch, **VET stock/price/MOQ**. |

## 4. Chemistry specialists — LTO (lithium-titanate)

| Supplier | URL | Ships from | Products | Chemistries / form factors | Price? | MOQ | CH/EU + customs | Confidence & notes |
|---|---|---|---|---|---|---|---|---|
| SeLian Energy | https://selianenergy.com/collections/lto-yinlong-cell | China + **EU stock** | LTO cylindrical cells | Yinlong LTO 2.3V 30/35/40Ah (66160H) | Yes ($190–369) | **6 pcs** (6–24) | "price incl. shipping + VAT, door-to-door" in EU; CH import. | High — clear EU-stock LTO specialist. |
| BatteryFinds | https://batteryfinds.com/product/yinlong-40ah-lithium-titanate-battery/ | China + **EU warehouses (DE×2, PL)** | LTO cylindrical cells | Yinlong LTO 2.3V 35/40Ah | Yes ($360 / 6 cells) | **6 pcs** | DPD/UPS/TNT from DE/PL 3–7 days; CH import. | High — price + 6-cell MOQ confirmed. |

*LTO note: single-cell MOQ effectively doesn't exist — 6-cell matched sets are the practical one-off unit.*

## 5. LiPo / RC pack sellers

| Supplier | URL | Ships from | Products | Chemistries / form factors | Price? | MOQ | CH/EU + customs | Confidence & notes |
|---|---|---|---|---|---|---|---|---|
| HobbyKing | https://hobbyking.com/batteries-chargers/batteries/lipoly-batteries.html | EU / UK / Global warehouses | RC LiPo/LiHV packs, chargers, some Li-ion/LiFePO4 | LiPo (1S–6S+), LiHV, LiFe RX packs | Yes | 1 | EU/UK warehouse smoother; Global (HK/CN) = import. | Med-High — bot-blocked (403); **VET which warehouse holds the item** (EU stock thin). |
| Gens Ace / Tattu (EU store) | https://gensace.de/collections/tattu | Germany (EU) | RC/FPV/UAV LiPo packs | LiPo / LiHV (1S–14S, R-Line, smart) | Yes (€7.99–309) | 1 | EU domestic; CH import VAT. | High — official EU store, live EUR prices. |
| ChinaHobbyLine (CNHL) EU | https://chinahobbyline.com/collections/eu-warehouse | **EU warehouse (DE + PL)** | RC/FPV LiPo packs | LiPo / LiHV | Yes | 1 | DHL/GLS/DPD from EU, 1–3 days; CH import. | High — in-EU stock, single units, DDP. |
| Kopterworx | https://www.kopterworx.com/shop/lipo-chargers/batterries/gensace.html | Slovenia/Croatia (EU) | RC/FPV LiPo packs, chargers | LiPo (GensAce/Tattu + others) | Yes (€) | 1 | EU domestic; CH import VAT. | Med-High — **VET live stock**. |

## 6. BMS suppliers

| Supplier | URL | Ships from | Products | Chemistries / config | Price? | MOQ | CH/EU + customs | Confidence & notes |
|---|---|---|---|---|---|---|---|---|
| JKBMS (Jikong) official | https://www.shop.jkbms.com/shop/ | China | Smart BMS + active balancers | Li-ion / LiFePO4 / LTO, 4S–24S | Yes ($70–219) | 1 | China→CH/EU; free ship >$150; import VAT. | High — live prices + single-unit confirmed. |
| Daly (official AliExpress) | https://daly.aliexpress.com/store/4165007 | China (+ EU-warehouse listings) | BMS (common-port, smart, LCD) | Li-ion / LiFePO4 / LTO, 3S–24S | Yes | 1 | AliExpress CH/EU; IOSS/import VAT. | High — your reference combo; also bmsdaly.com. **VET exact figure**. |
| JBD / Jiabaida (official) | https://www.aliexpress.com/store/911735067 | China | Smart BMS (BT/UART) | Li-ion / LiFePO4, 3S–30S | Yes | 1 | AliExpress CH/EU; IOSS/import VAT. | High — also jbdbms.com. |

*Also for DIY LFP: Seplos BMS (via AliExpress and EEL/Gobel kits) — not separately vetted.*

## 7. Complete-pack builders

| Supplier | URL | Ships from | Products | Chemistries / form factors | Price? | MOQ | CH/EU + customs | Confidence & notes |
|---|---|---|---|---|---|---|---|---|
| LiTime (ex-Ampere Time) DE | https://www.litime.de/ | **EU warehouse (DE / FR)** | Finished LiFePO4 packs, chargers | LiFePO4 12V/24V (100/200/300Ah) | Yes | 1 | DDP in EU 2–4 days. **EU-only — VET CH delivery.** | High for EU; Med for CH. |
| EM3ev | https://em3ev.com/ | China (Changzhou) | Custom & stock e-bike packs | Li-ion 36/48/52/72V (Samsung/Molicel) | Yes ($319–489) | 1 | China→CH/EU import; heavy Li-ion road/sea. EUR available. | Med-High — **VET CH shipping + import handling**. |
| Basengreen (Basen) EU | https://www.basengreen.com/product-category/eu-warehouse/ | China + **EU warehouse** | Finished LiFePO4 rack/wall packs, DIY kits, cells | LiFePO4 48V rack, 12/24V, cells | Yes | 1 (finished packs) | EU-warehouse road; CH import. | Med — **VET live pricing/stock**. |

---

## Excluded / borderline (checked, then dropped)

- **Distrelec.ch** — Swiss, public CHF prices, no import hassle, but mainly branded/protected consumer cells & packs, not bare prototyping cells. Handy for odd items; too narrow as a primary source.
- **Swiss-Sale.ch** — Swiss, public prices, consumer batteries only (Varta/Panasonic/Nitecore); not raw cells.
- **18650batteries.eu / WeSellCells.eu** — EU (NL), MOQ-friendly, priced, but **used/2nd-life** cells; fine for cheap powerwalls, poor for spec-accurate prototyping.
- **evlithium.com** — LTO/LFP, ships EU, but pricing reads wholesale/quote; no clean small-qty checkout — fails the price gate.
- **Alibaba storefronts** (docantech, dgjbd, winston made-in-china…) — MOQ/quote B2B; the sellers' AliExpress/EU-warehouse sites above are the priced retail channels.
- **Alexander Battery Tech / CM Batteries / custom OEM builders** — quote-only, high MOQ.
- **US cell shops** (18650batterystore, IMR, Liion Wholesale, Orbtronic) — great transparency + MOQ 1, but **can't air-ship loose lithium to the EU** — not realistically shippable to CH/EU.
- **Fetch note:** Nkon and HobbyKing block automated fetching (403); included on strong reputation + search evidence — confirm live price/stock manually.
