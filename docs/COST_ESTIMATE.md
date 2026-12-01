# Cost estimate

Rough numbers for the two generated boards, [`hw/`](../hw/DESIGN.md) (RP2040) and [`hw-v2/`](../hw-v2/DESIGN.md) (STM32G0B1).
The line items come from each board's BOM CSV. Prices are typical LCSC / DigiKey list prices from mid-2026, in USD.
They don't include import duties, tariffs or sales tax, which can add a lot for US orders.
Get a real quote before ordering.

## Board fabrication (both boards)

Both boards are 100 × 58 mm, 2-layer, 1 oz copper and 1.6 mm thick. That's within the budget prototype tier at JLCPCB
and similar fabs (up to 100 × 100 mm).

| Item | 5 boards | 100 boards |
|---|---|---|
| Bare PCB, 2-layer, HASL or lead-free HASL | $2–5 | $25–40 |
| ENIG finish (optional, flatter pads for the 0.4 mm QFNs) | +$15–20 | +$30–50 |
| Shipping, economy to the US/EU | $15–30 | $30–60 |

## Components per board

Prices are for one board's worth when ordering parts for about 5 to 10 boards. At 100+ boards the ICs cost about 20–30 % less.

| Part | Refs | `hw/` | `hw-v2/` | Notes |
|---|---|---|---|---|
| BQ25798RQMR charger | U2 | $3.00–4.00 | $3.00–4.00 | Most expensive IC |
| MCU | U4 | $0.80–1.00 (RP2040) | $2.50–3.50 (STM32G0B1CBT6) | |
| W25Q16JVSSIQ flash + 12 MHz crystal | U6, Y1 | $0.40–0.60 | — | The STM32 has its own flash and runs from HSI48 |
| HUSB238 PD sink | U1 | $0.30–0.50 | — | hw-v2 uses the STM32's UCPD |
| TPS565208 5 V buck | U3 | $0.25–0.40 | $0.25–0.40 | |
| MCP1703A 3.3 V LDO | U7 | $0.35–0.50 | $0.35–0.50 | |
| USBLC6-2SC6, 2N7002, AO3401A ×2 | U5, Q1–Q3 | $0.15 | $0.20 | |
| SRP7028A inductors ×2 | L1, L2 | $1.00–1.50 | $1.00–1.50 | |
| USB-C receptacles ×2 (TYPE-C-31-M-12) | J1, J2 | $0.40–0.60 | $0.40–0.60 | |
| Keystone 1042 18650 holders ×2 | BT1, BT2 | $6.00–7.00 | $6.00–7.00 | Most expensive line. Generic SMD 18650 holders cost about $0.50 each but don't match the footprint. |
| Buttons, headers, JST VH, NTC, LEDs | | $1.00–1.50 | $0.80–1.30 | |
| Resistors and capacitors (~50) | | $0.50–1.00 | $0.40–0.80 | MLCCs over 10 µF make up most of this |
| **Parts total** | | **~$14–18** | **~$15–20** | About $8–11 without the battery holders |

### Cells

Use either two 18650 cells in the holders or a 2S pack on J4, never both. The board has no BMS, so cells in the holders
must be **protected** 18650s, which have a protection circuit built into the cell. Check that they fit the Keystone 1042: protected cells are
about 69 mm long, not 65 mm. Protected cells cost about **$6–12 each** from a reputable seller, so **$12–24 per board**.
A 2S pack with its own BMS and a JST VH lead costs about the same. Very cheap cells are usually relabelled or overrated.

## Assembly (JLCPCB-style PCBA)

| Item | 5 boards | 100 boards |
|---|---|---|
| Setup and stencil | $10–35 | $10–35 |
| Extended-part loading fees (~8–12 non-basic parts at ~$3 each) | $25–35 | $25–35 |
| Solder joints (~250–300 per board) | ~$2–3 | ~$40–50 |
| Hand-soldered through-hole headers (J3, J4, J6) | $0–5 | $10–30 |

Setup costs $10 on the economic line and $25–35 on the standard line. The 0.4 mm-pitch VQFN BQ25798 and the 0.5 mm USB-C
footprints may need the standard line. To save the THT fee, leave the pin headers off and solder them yourself.

## Totals

| | 5 assembled boards | 100 assembled boards |
|---|---|---|
| `hw/` (RP2040) | ~$160–230 (**~$32–46 each**) | ~$1,400–1,900 (**~$14–19 each**) |
| `hw-v2/` (STM32G0B1) | ~$170–240 (**~$34–48 each**) | ~$1,500–2,000 (**~$15–20 each**) |
| Plus cells | +$12–24 per board | +$10–20 per board |

**What drives the cost:**
- In small runs, fixed fees (setup, extended-part loading, shipping) are about half the total.
- After that, the two Keystone holders cost more than all the ICs except the BQ25798.
- To cut cost, swap the holders for a cheaper SMD clip. In large runs, use an external 2S pack on J4 and leave the holders unpopulated.
