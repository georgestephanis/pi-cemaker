# Cost estimate

Rough numbers for the generated boards: [`hw/`](../hw/DESIGN.md) (RP2040), [`hw-v2/`](../hw-v2/DESIGN.md) (STM32G0B1) and, [at the end](#hw-mod-hand-solderable-module-kit), the hand-solderable [`hw-mod/`](../hw-mod/DESIGN.md).
The line items come from each board's BOM CSV. Prices are typical LCSC / DigiKey list prices from mid-2026, in USD.
They don't include import duties, tariffs or sales tax, which can add a lot for US orders.
For hw-v3 at volume (100/1k/5k), landed cost and retail pricing, see [PRICING.md](PRICING.md).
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
| MCU | U4 | $0.80–1.00 (RP2040) | $1.50–2.50 (STM32G0B1CBT6) | Matches [`hw-v2/DESIGN.md`](../hw-v2/DESIGN.md#cost) |
| W25Q16JVSSIQ flash + 12 MHz crystal | U6, Y1 | $0.40–0.60 | — | The STM32 has its own flash and runs from HSI48 |
| HUSB238 PD sink | U1 | $0.30–0.50 | — | hw-v2 uses the STM32's UCPD |
| TPS565208 5 V buck | U3 | $0.25–0.40 | $0.25–0.40 | |
| MCP1703A 3.3 V LDO | U7 | $0.35–0.50 | $0.35–0.50 | |
| USBLC6-2SC6, 2N7002 (+ AO3401A ×2 on hw-v2) | U5, Q1 (+ Q2, Q3) | $0.10 | $0.20 | |
| SRP7028A inductors ×2 | L1, L2 | $1.00–1.50 | $1.00–1.50 | |
| USB-C receptacles ×2 (TYPE-C-31-M-12) | J1, J2 | $0.40–0.60 | $0.40–0.60 | |
| Keystone 1042 18650 holders ×2 (optional, DNP) | BT1, BT2 | ($6.00–7.00) | ($6.00–7.00) | Marked do-not-place, so they're not in the PCBA BOM. Hand-fit them only if you use cells instead of a J4 pack. |
| Buttons, headers, JST VH, NTC, LEDs | | $1.00–1.50 | $0.80–1.30 | |
| Resistors and capacitors (~50) | | $0.50–1.00 | $0.40–0.80 | MLCCs over 10 µF make up most of this |
| **Parts total (assembled)** | | **~$8–11** | **~$8–11** | $14–18 with the holders. The two BOMs come out roughly even. |

### Cells

Use either two 18650 cells in the holders or a 2S pack on J4, never both. The board has no BMS, so cells in the holders
must be **protected** 18650s, which have a protection circuit built into the cell. Check that they fit the Keystone 1042: protected cells are
about 69 mm long, not 65 mm. Protected cells cost about **$6–12 each** from a reputable seller, so **$12–24 per board**.
A 2S pack with its own BMS and a JST VH lead costs about the same. Very cheap cells are usually relabelled or overrated.

## Assembly (JLCPCB-style PCBA)

| Item | 5 boards | 100 boards |
|---|---|---|
| Setup and stencil, top side only | $10–35 | $10–35 |
| Extended-part loading fees (~8–12 non-basic parts at ~$3 each) | $25–35 | $25–35 |
| Solder joints (~250–300 per board) | ~$2–3 | ~$40–50 |
| Through-hole connectors (J3, J4 on hw/; none on hw-v2: J3/J6/J7 are DNP and its JLC files leave J4 to hand-solder) | $0–5 | $10–30 |

Every assembled part is on the top side. The holders (BT1, BT2) are the only parts on the back, and they're marked do-not-place,
so the board needs single-sided assembly only. Setup costs about $10 on the economic line and $25–35 on the standard line.
The 0.4 mm-pitch VQFN BQ25798 may need the standard line. To save the THT fee, leave J3 and J4 off and solder them yourself. On hw-v2, J3, J6 and J7 are already DNP and the JLC files already leave J4 off.

## Totals

| | 5 assembled boards | 100 assembled boards |
|---|---|---|
| `hw/` (RP2040) or `hw-v2/` (STM32G0B1) | ~$95–170 (**~$19–34 each**) | ~$850–1,250 (**~$8.50–12.50 each**) |
| Plus a battery | +$12–24 per board for a 2S pack, or about +$18–31 for hand-fitted holders and protected cells | about the same |

**What drives the cost:**
- In small runs, fixed fees (setup, extended-part loading, shipping) are about half the total.
- After that, the BQ25798 is the most expensive part.
- If you fit the holders, the two Keystone 1042s cost more than all the ICs. A J4 pack is the cheaper choice.

## `-kit` boards (partial PCBA, finish by hand): EOL

**End of life:** a failed experiment, never built and not maintained. hw-v3 has no kit variant.

`hw/export.sh` and `hw-v2/export.sh` also build `pi-ups-kit` and `pi-ups-v2-kit`. They have the same circuit and board size.
The fab places the fine-pitch ICs (BQ25798, MCU, and the HUSB238 on `hw/`), both USB-C jacks, the crystal on `hw/` and the 0603 passives that sit beside them.
The `-kit` pos file lists only those parts, and the `Fit` column in the `-kit` BOM marks each line `fab` or `hand`.
The builder solders the rest: 25–35 0805 resistors and caps, the LEDs, the SOT-23 parts, the SOIC flash on `hw/`, the inductors, the buttons and the connectors.

| Item | 5 boards | 100 boards |
|---|---|---|
| Bare PCB and shipping | as above | as above |
| Setup and stencil, top side only | $10–35 | $10–35 |
| Extended-part loading fees (~4–6 parts) | $10–20 | $10–20 |
| Solder joints (~150–180 per board) | ~$1–2 | ~$25–30 |
| Fab-placed parts | ~$5–7 per board | ~$4–6 per board |
| Hand-solder parts, bagged | ~$4–5 per board | ~$3–4 per board |
| **Total** | **~$85–155 (~$17–31 each)** | **~$800–1,200 (~$8–12 each)** |

The kit saves about $2–4 per board at 5 boards and under $1 at 100. The parts cost the same whoever places them; the saving is the smaller setup and joint fees.
Its value is a board people can build, not a lower price. The bagging and kitting labour is not included.

## `hw-mod/` (hand-solderable module kit)

[`hw-mod/`](../hw-mod/DESIGN.md) has no PCBA. Buy the bare board and the modules, and solder it yourself.
The board is 110 × 64 mm, 2-layer. At JLCPCB that is just over the 100 × 100 mm budget tier, so the bare board
costs a little more than the figures above. Module prices are the makers' own single-unit list prices.

| Item | Per board, 5 boards | Per board, 100 boards | Notes |
|---|---|---|---|
| Bare PCB (110 × 64 mm, 2-layer, HASL) | $2–3 ($8–15 per lot of 5) | $0.40–0.60 ($40–60 per lot) | Plus $15–30 / $30–60 shipping per order |
| Pololu D36V50F5 5 V 5.5 A buck (#4091) | $44.95 | ~$35–40 | Most of the cost. The D24V50F5 ($32.95) is cheaper but has a different pinout and size, so it needs a footprint change. |
| Adafruit INA238 (#6349) | $10.95 | $8.76 | |
| Adafruit HUSB238 (#5807) | $5.95 | ~$4.80 | |
| Raspberry Pi Pico / Pico 2 | $4–5 | $4–5 | |
| TP5100 2S charger module | $1–2 | ~$1 | Generic, from AliExpress or similar |
| SB560 ×2, 1N5819, L78L05, 2N7000 ×2 | ~$1.50 | ~$0.80 | |
| Screw terminals, JST VH, headers, button, LEDs | ~$2–3 | ~$1.50 | Includes female headers for the modules |
| 1206 resistors and caps (~15) | ~$0.30 | ~$0.10 | |
| **Total per board** | **~$73–78** | **~$56–62** | Plus a 2S pack, as above. Plus shipping. |

That table is the **pro** board. The **budget** board (`build.py budget`) wires generic modules to screw terminals:

| Item | Per board, 5 boards | Per board, 100 boards | Notes |
|---|---|---|---|
| Bare PCB (100 × 64 mm, inside the 100 × 100 mm tier) | $1–2 | $0.30–0.50 | |
| 12 V USB-C trigger (CH224K / IP2721) | ~$1 | ~$0.60 | Or a 12 V barrel supply |
| INA226 module, 10 mΩ shunt | ~$2 | ~$1.50 | Not the R100 version |
| Mini560 Pro 5 V / 5 A buck | ~$2 | ~$1.50 | |
| Raspberry Pi Pico / Pico 2 | $4–5 | $4–5 | A pin-compatible clone saves ~$2 |
| TP5100, diodes, TO-92s | ~$2.50–3.50 | ~$1.80 | As above |
| Screw terminals, headers, button, LEDs, 1206s | ~$3–4 | ~$2 | Three more terminals than pro |
| **Total per board** | **~$16–20** | **~$12–14** | Plus a 2S pack and shipping |

**What drives the cost:** on pro, the Pololu buck is about 60 % of the total. On budget, the Pico is.
The budget buck costs about a third to half of the battery runtime (see `hw-mod/DESIGN.md`, "Variants").
