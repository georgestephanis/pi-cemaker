# Pricing and go-to-market: hw-v3 at volume

A working estimate for selling the hw-v3 board, to compare a crowdfunding campaign with taking it to a
distributor like Adafruit. Figures are USD, December 2026, from LCSC/JLCPCB/DigiKey listings and published
fee schedules (sources at the end). LCSC and JLC price breaks were read from cached listings, so **re-run the
BOM through JLCPCB's quote tool before committing to a price.** `(est)` means extrapolated, not read.

## 1. Cost to build one board

hw-v3 BOM (`hw-v3/pi-ups-v3-bom.csv`), assembled by JLCPCB, single-sided, HASL, no cells.

| Line | 100 | 1,000 | 5,000 |
|---|---|---|---|
| BQ25798 charger | $1.82 | $1.47 | $1.40 (est) |
| STM32G0B1CBT6 | $1.60–1.90 (est) | $1.11–1.39 | $1.05–1.30 (est) |
| TPS565208, MCP1703A, USBLC6, HY2120 | $0.85 | $0.68 | $0.63 |
| FETs (AON7544 ×2, AO3401A ×2, 2N7002) | $0.30 | $0.23 | $0.20 |
| Inductors, LCSC 7×7 moulded pair (Bourns SRP7028A: +$0.5–1.5, 14–18 wk lead) | $0.75 | $0.40–0.75 | $0.35–0.65 |
| USB-C ×2, button, NTC, LEDs | $0.60 | $0.45 | $0.40 |
| Passives (~45) | $0.50 (est) | $0.30–0.45 | $0.25 |
| PCB, 100 × 58 mm 2-layer HASL | $0.35–0.50 | $0.25–0.35 | $0.20–0.28 |
| Assembly (setup, stencil, ~300 joints, ~14 extended parts) | $1.05–1.30 | $0.54–0.65 | $0.49–0.55 |
| **Assembled board** | **$7.60–9.90** | **$5.10–7.20** | **$4.60–5.80** |

### Landed cost per unit (what one boxed unit costs you)

| Line | 1,000 | 5,000 | Notes |
|---|---|---|---|
| Assembled board | $6.20 | $5.20 | Midpoints from above |
| Two 18650 holders (LCSC clips) | $0.60–1.60 | $0.50–1.20 | Keystone 1042 instead: ~$5 a pair |
| USB-C to C cable | $0.60–1.10 | $0.50–0.90 | Optional |
| Programming and functional test | $0.50–1.00 (est) | $0.30–0.60 (est) | Pogo jig on J5 + a load test. JLC won't flash for you. |
| Bag, box, insert card | $0.40–0.80 (est) | $0.30–0.60 (est) | |
| Freight China → US | $0.30–0.60 (est) | $0.20–0.40 (est) | Boards only, no cells |
| US import duty on the PCBA | $1.50–2.70 | $1.30–2.20 | ~25–37.5 % of value, HTS-dependent. Get a broker ruling. |
| Spares and yield loss (3 %) | $0.30 | $0.25 | |
| **Landed COGS, no cells** | **~$10–14** | **~$9–12** | |

**Fixed costs,** paid once and spread over the run:

| Item | Cost | Per unit at 1k | Per unit at 5k |
|---|---|---|---|
| FCC Part 15B (SDoC; no exemption fits a retail charger) | $1,500–5,000 | $1.50–5.00 | $0.30–1.00 |
| CE (EMC + RoHS; LVD doesn't apply under 50 V) | €800–2,200 | ~$1–2 | ~$0.2–0.5 |
| EU battery/WEEE registration, if you sell into the EU | a few hundred €/yr | small | small |
| Test jig, pre-production run, samples | $500–1,500 (est) | $0.50–1.50 | $0.10–0.30 |
| **Fixed total** | **~$3,000–9,000** | **~$3–8** | **~$0.6–1.8** |

So a fully loaded unit is about **$13–22 at 1k** and **$10–14 at 5k**.

### Cells: leave them out

- Every competitor ships without cells except SunFounder's PiPower 5.
- Shipping cells brings in UN38.3, hazmat handling and USPS ground-only rules, plus the $50 non-compliance fee
  enforced since July 2026. International post won't take loose cells.
- Reputable protected 18650s cost $5–8 each at 1k, plus about 41 % US duty on China-made cells. That adds
  $14–23 to COGS, and the retail price would rise with it.
- Sell the board with holders and point buyers to cells they can get locally. A "with cells" tier only makes sense
  domestically, through a distributor that already ships batteries.

## 2. What it should sell for

### Competitors (Pi 5 UPS boards, 2× 18650 class)

| Product | Price | Cells | Pi 5 at 5 A | How it reports battery |
|---|---|---|---|---|
| Waveshare UPS HAT (B) | $23 | No | Yes | I2C script |
| Waveshare UPS HAT (E), 4× 21700 | $33 | No | Yes | I2C script |
| SunFounder PiPower 5 | $35 | Yes | Yes | Own software |
| Geekworm X1200 | $45 | No | Yes | I2C script |
| Geekworm X1202, 4× 18650 | $50 | No | Yes | I2C script |
| PiSugar 3 Plus | ~$50 | Yes (pouch) | No (3 A) | I2C + web UI |

**None of them shows up as a standard USB UPS.** They all need an I2C script or a vendor daemon. Pi-cemaker shows up
to NUT, Home Assistant, upower, Proxmox and TrueNAS with no software at all (see [COMPATIBILITY.md](COMPATIBILITY.md)).
It's also a separate board on a cable, not a HAT, so it suits cases, decks and Pi 5s with an NVMe HAT.
That supports pricing above Waveshare and at Geekworm's level.

### Recommended price

Hobby electronics retail at about **3–4× landed COGS**. At $10–14 that's **$35–50**.

- **MSRP: $39** for the board with holders, no cells. That's under Geekworm, and the HID feature justifies it over Waveshare.
- **$45** with a USB-C cable and a printed 18650 cradle, if you offer that.

## 3. Channel comparison at $39 MSRP, 1,000 units

Margin is per unit after channel fees and the ~$12 landed COGS. It is before fixed costs (~$3–8 per unit at 1k) and your time.

| | Kickstarter (self-fulfil) | Crowd Supply | Adafruit wholesale | Adafruit / licensing |
|---|---|---|---|---|
| Price you get | $39 (early bird ~$32) | $39 | ~$23–27 (30–40 % off MSRP) | Royalty on their sales |
| Platform + payments | 5 % + ~3–5 % | 12 % + 3.75 % | — | — |
| Pledge manager | BackerKit ~5 % (or 2–3.5 %) | included | — | — |
| Fulfilment | You: ~$2–4 per unit labour + packaging, plus postage charged to backers | $5–6 per item; they ship, import and handle support | You ship cartons to Adafruit | Adafruit builds, stocks, ships |
| Tariff / importer | You | Mouser can be importer of record | You | Adafruit |
| **Margin per unit** | **~$19–21** ($14–16 at early bird) | **~$15–16** | **~$11–15** | **~$1–3 (est)** |
| After the campaign | You run a store or find a distributor | Mouser carries it at ~57 % of retail | Ongoing reorders, $500 minimum order | Hands-off |
| Your risk | Highest: manufacturing, fulfilment, support, customs | Medium: you still build it | Medium: inventory | Lowest |

Notes:
- **Kickstarter** requires a working prototype demonstrating every claimed feature. No photoreal renders. It's
  all-or-nothing. Late delivery is the norm: studies of hardware campaigns found a quarter to a third shipped on time.
  Overfunding by 10× roughly halves the on-time rate.
- **Crowd Supply** is built for open hardware like this. Its audience already knows NUT and Home Assistant, and it
  lands you in Mouser's catalogue afterwards. It costs more per unit than Kickstarter but removes the fulfilment,
  customs and support work.
- **Adafruit** publishes no designer, royalty or partner programme. They have carried community designs, but on
  terms nobody has published, so expect to negotiate. Two realistic shapes:
  - You manufacture and sell to them at the distributor discount.
  - They license the design, build it under their brand and pay a royalty. 5–10 % of their price is a common
    industry figure, but it's unverified for Adafruit.

  SparkFun, by contrast, publishes both routes. SparkFun and Adafruit split in January 2026, so the two are now
  separate pitches.

### Break-even for a campaign

Fixed costs of ~$6k (midpoint) at ~$17 margin per unit come to about **350 units**. A goal of **$15–20k**
(400–500 backers at $39) covers fixed costs and a 1k production run with a buffer. Under ~300 units, JLC's per-order
fees and the compliance testing dominate. Then a Tindie / small-batch run at ~$45, sold as a dev kit, is more honest
than a campaign.

## 4. Recommendation

1. **Finish v3 bring-up first.** The PD source, DR_Swap and ship mode are untested on hardware. Both Kickstarter
   and any distributor will want a board that does everything the page claims.
2. **Pitch Crowd Supply as the primary route.** Its fit with the audience, fulfilment, importer-of-record and
   Mouser follow-on are worth the extra ~7 % in fees for a one-person project.
3. **Approach Adafruit in parallel,** with the HID-UPS angle and a working demo against Home Assistant / NUT.
   Ask whether they'd stock it wholesale or license it. The answer sets the ceiling on effort.
4. **Price at $39 without cells.** Charge shipping separately. Hold the early-bird at $32 for the first 100–200.
5. **Before quoting backers,** get a JLC volume quote on the actual BOM, a customs broker's HTS ruling on the
   PCBA, and an FCC 15B quote from a lab.

## Sources

Parts and fab: LCSC C2876593, C2847904, C2650336, C144183, C7519, C116509, C315567, C15127, C8545, C165948,
C318884, C13564, C49232935, C2979182; https://jlcpcb.com/help/article/pcb-assembly-price ;
https://jlcpcb.com/news/jlcpcb-fr4-pcb-price-adjustment-august2026 ;
https://www.digikey.com/en/products/detail/keystone-electronics/1042/2745668

Crowdfunding: https://help.kickstarter.com/hc/en-us/articles/115005028634-What-are-the-fees ;
https://help.kickstarter.com/en-us/articles/16236428-what-are-the-rules-for-hardware-and-product-design-projects ;
https://www.crowdsupply.com/apply ; https://www.crowdsupply.com/tariffs ; https://www.backerkit.com/project_fees ;
https://avc.com/2015/12/the-kickstarter-fulfillment-report/ (2015)

Distributors: https://www.adafruit.com/distributors ;
https://learn.sparkfun.com/tutorials/how-to-sell-your-widget-on-sparkfun/all ;
https://www.theregister.com/2026/01/15/sparkfun_cuts_ties_with_adafruit/ ;
https://hackaday.com/2018/12/06/your-bom-is-not-your-cogs (2018)

Compliance and shipping: https://www.law.cornell.edu/cfr/text/47/15.103 ; https://compliancegate.com/fcc-sdoc ;
https://www.compliancegate.com/ce-marking-cost/ ; https://pe.usps.com/text/pub52/pub52apxc_033.htm

Tariffs: https://www.federalregister.gov/documents/2024/09/18/2024-21217 ;
https://chinaprospect.com/tariffs-on-lithium-ion-batteries-from-china/ ;
https://www.ourpcb.com/blog/china-us-pcb-tariffs-2026. These change often; check CBP before ordering.

Competitors: https://geekworm.com/collections/raspberry-pi-5-ups ;
https://www.waveshare.com/product/raspberry-pi/hats/interface-power/ups-hat-b.htm ;
https://magazine.raspberrypi.com/articles/pipower-5
