# hw-v3/: Pi UPS v3 (draft), STM32G0B1

**Draft.** A copy of [hw-v2](../hw-v2/DESIGN.md) that works through its "Next revision" list (see
[Status](#v3-status) below). Everything else here describes v2 and still applies.

v2 of the board in [`hw/`](../hw/DESIGN.md). The power stage is unchanged: BQ25798 charger, TPS565208
5 A buck, MCP1703A LDO, 2S cells in the holders or on J4. What changes is the controller. One
STM32G0B1 replaces the RP2040, its flash, its crystal and the HUSB238. Its two UCPD ports make J1 a
PD sink and J2 a PD **source**, which is what a Pi 5 needs for full USB current.
Claims marked **(verify)** have not been checked against a datasheet yet (AGENTS.md §5, issue #19).
Check them before ordering boards.

**Firmware:** `firmware/stm32/` builds the shared sources for this board (TinyUSB HID + CDC, the
BQ25798 over I2C1, `gauge.h` for SoC, and `pd.c`, USB PD on both ports, **untested on hardware**). The UCPD1 sink on J1 takes the highest fixed PDO
up to 12 V and sets the BQ25798's IINDPM to the contract's current. The UCPD2 source on J2 presents Rp 3 A,
reads the cable's e-marker over SOP' with VCONN on, and offers one 5 V PDO: 5 A with a 5 A e-marked cable,
3 A otherwise. J2 VBUS stays on throughout.

```
J1 USB-C in ── CC1/CC2 ── STM32 UCPD1 (sink: asks for 12 V)
   VBUS ── BQ25798 buck-boost NVDC charger ── SYS ─┬─ TPS565208 → +5V1 → J2 VBUS (EN = PB12, 10k pull-up)
                 │ BAT: J4 pack or BT1+BT2         └─ MCP1703A → +3V3 → STM32
J2 USB-C to Pi ── CC1_OUT/CC2_OUT ── STM32 UCPD2 (source: 5 V / 5 A PDO), Q2/Q3 put VCONN on the unused CC
               ── D+/D- ── USBLC6 ── STM32 USB FS (HID Power Device to the Pi)
```

## What changed from v1

| v1 | v2 | Why |
|---|---|---|
| HUSB238, R1/R2 | UCPD1 on J1 CC1/CC2 | One less chip, and firmware sees the whole PD contract. |
| Rp 10k on J2 (Type-C 3 A) | UCPD2 source, VCONN FETs Q2/Q3 | A real 5 V / 5 A PDO, so `usb_max_current_enable` hacks aren't needed. Needs a 5 A e-marked cable. |
| RP2040 + W25Q16 + 12 MHz crystal + BOOTSEL | STM32G0B1CBT6 (LQFP-48) | Flash on chip. Crystal-less USB (HSI48 + CRS). An empty part boots ST's USB DFU ROM **(verify AN2606)**, so no button is needed. |
| 27 Ω USB series resistors | none | The STM32 FS PHY has them inside **(verify)**. |
| — | J6, J7 headers (DNP), TP1–TP9 | UART, I2C and spare GPIO on J6; button, charger INT/CE, buck EN on J7. Test pads on VBUS, SYS, BAT, +5V and +3V3, and SWD pads (GND, SWDIO, SWCLK, NRST). |

## Dead battery

With a flat pack, the MCU is unpowered, so UCPD1 can't present Rd and a Type-C source won't turn on
VBUS. To avoid that, UCPD1_DBCC1/DBCC2 (PA9/PA10) are tied to CC1/CC2. That gives the dead-battery
Rd in hardware **(verify the pairing and behaviour in RM0444)**. The source then gives 5 V, and the
BQ25798 (buck-boost) charges 2S from 5 V. SYS comes up and the LDO starts the MCU. Firmware then enables
UCPD1's own Rd, clears the dead-battery strobe and negotiates 12 V (`firmware/stm32/pd.c`).

## The 5 A path to a Pi 5

- UCPD2 presents Rp and runs the source policy. It offers a 5 V / 5 A PDO only when the cable's
  e-marker says 5 A. Reading the e-marker needs VCONN on the CC pin that isn't carrying comms. Q2/Q3
  (AO3401A P-FETs from +3V3, gate pull-ups so they're off in reset) switch it. Type-C allows VCONN
  down to 3.0 V **(verify for the cable)**. The UCPD pins must tolerate VCONN on the other CC **(verify)**.
- J2 VBUS is still always live while 5V_EN is high. That keeps v1's fail-on behaviour: a crashed
  MCU never drops the Pi. Firmware can now gate it on attach detection if wanted.
- Without the PD firmware (MCU in reset), J2 has no Rp, and the Pi sees a plain 5 V supply. It still
  boots, with USB limited to 600 mA.

## Pin map (STM32G0B1CBT6, LQFP-48)

Order the plain CBT6, no `N` suffix and no substitutes: the …T6N puts VSS/VDDIO2 on pins 30/31.
PD1/PD3 (UCPD2 DBCC) float, so firmware sets SYSCFG UCPD2_STROBE early to drop the dead-battery Rd on J2's CC pins.


| Pin | Port | Use |
|---|---|---|
| 4, 5, 6 / 7 | VBAT, VREF+, VDD / VSS | +3V3 / GND. C16 100n + C17 4u7 on VDD, C18 100n on VREF+ |
| 10 | NRST | C19 100n, TP9 |
| 11, 12, 15, 16 | PA0, PA1, PA4, PA5 | J6 spare GPIO / ADC |
| 13, 14 | PA2, PA3 | J6 UART: USART2 TX / RX |
| 19–21 | PB0–PB2 | LEDs D1–D3 (power, battery, fault) |
| 22 | PB10 | Button SW1 to GND (internal pull-up) |
| 23 | PB11 | Q1 → J3 Pi PWR_BTN (high = press) |
| 24 | PB12 | Buck EN. 10k pull-up, fail-on |
| 28, 29 / 27, 32 | PA8 + PA9 / PB15 + PA10 | J1 CC1 / CC2: UCPD1_CC1 + DBCC1, UCPD1_CC2 + DBCC2 |
| 33, 34 | PA11, PA12 | USB DM / DP to J2 through USBLC6. Default mapping: leave SYSCFG PA11_RMP/PA12_RMP clear, or PA9/PA10 (DBCC) take these pins |
| 35, 36 | PA13, PA14 | SWDIO, SWCLK (TP7, TP8). PA14 is also BOOT0 |
| 38, 40 | PD0, PD2 | J2 CC1_OUT / CC2_OUT: UCPD2_CC1 / CC2 |
| 37, 42 | PA15, PB3 | VCONN1_EN / VCONN2_EN (Q2 / Q3 gates, low = on) |
| 44 | PB5 | BQ25798 INT |
| 45, 46 | PB6, PB7 | I2C1 SCL / SDA. BQ25798 at 0x6B, also on J6. 4.7k pull-ups |

Free: PC6/PC7, PB4, PB8/PB9, PB13/PB14, PD1/PD3, PF0/PF1, PA6/PA7, PC13–15. ponytail: not brought
out, because each one costs routing room. Add them to J6 when a use turns up.

## J6 expansion (1x10, 2.54 mm, bottom edge, DNP)

| 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|
| +3V3 | GND | TX (PA2) | RX (PA3) | SCL | SDA | PA0 | PA1 | PA4 | PA5 |

3.3 V logic. The UART suits a Pi GPIO console or a debug log. The I2C bus is shared with the charger,
so keep added devices clear of 0x6B.

## J7 hack header (1x5, 2.54 mm, bottom left, DNP)

| 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|
| GND | BTN | INT | CE | EN |

- **BTN** is in parallel with SW1. Wire a front-panel button from BTN to GND.
- **INT** is the BQ25798 interrupt (open drain, 10k pull-up). It's for a scope or a second listener.
- **CE** pulled high stops charging. R3 holds it low. Use it for a thermal or lid switch.
- **EN** is the 5 V buck enable (PB12, 10k pull-up). Pulling it low drops the Pi's 5 V, but only while the
  firmware leaves PB12 as an input. Otherwise the MCU fights it.

## Status block (bottom edge, optional)

D1–D3 and SW1 sit on the bottom edge, so a case slot or light pipe can show the LEDs and reach the button.
The block is optional. If you leave off D1–D3, R22–R24 and SW1, the board works the same: the LED pins drive
nothing, and PB10's internal pull-up reads the missing button as never pressed. The Pi still gets state over USB,
and BTN on J7 takes a case-mounted button. The parts stay fitted by default: they cost a few cents and they're the
only sign of life during bring-up. Delete their lines from the BOM and pos file to order a board without them.

J3, J6 and J7 are do-not-place: they're off the PCBA BOM and pos file. Solder on a header, or solder wires straight
to the holes.

SWD is on bare pads TP6–TP9 (GND, SWDIO, SWCLK, NRST) above the MCU, with +3V3 on TP5. Use pogo pins
or solder wires to an ST-Link or a Pi running OpenOCD. A Tag-Connect's locating holes land under BT1,
and routing SWD out to J6 starved the router. The header sits below the holders, where its THT pins don't hit them.

## Cost

The STM32 is not cheaper than the RP2040 on its own. STM32G0B1CBT6 is about $2.28 at 1 and $1.20 at
1k (LCSC C2847904). The RP2040 is about $1.00 at 1 and $0.70 at 1k (LCSC C2040). But v2 also drops
the HUSB238, the QSPI flash, the crystal, the BOOTSEL switch and four resistors. That makes the BOM
roughly even, and v2 gets the PD source and the unused pins. **(verify current prices)**

## Unchanged from v1

The charger settings, limits, battery options and layout rules are as in [`hw/DESIGN.md`](../hw/DESIGN.md).
The board is still 100 × 58 mm and 2-layer, so it fits the 100 × 100 mm budget-prototype tier. Its corners are rounded to R3, centred on the M2.5 mounting holes, so it drops into a case with radiused inside corners.

## 18650 cradle

BT1/BT2 and the mounting holes are where v2 has them, so [`../hw-v2/cradle.py`](../hw-v2/cradle.py) and
`pi-ups-v2-18650-cradle.step` fit this board too.

## v3 status

Done:
- J1 and J2 moved 1.5 mm outward, so the USB-C shell sits 1 mm past the board edge (v2: 0.5 mm inside).
  Their height along the edge is unchanged.
- C3, C5, C8, R9 and R11 turned around so their signal pads face the pins they serve. R3 and C18 look backwards
  but aren't: their GND pads take fixed ties (U2's boxed-in GND vias, and C19).
- 2S protection for BT1/BT2, so the holders take unprotected cells. U8 (HY2120-CB) watches each cell
  (BAT and `CELL_MID` against B-) and opens Q4/Q5 (back-to-back AON7544, ~5 mΩ each) in BT2's negative
  lead: B- (`BAT_N`) → Q4 → Q5 → GND. Trips: 4.28 V over, 2.90 V under, ≥10 A over-current (200 mV across
  the FETs), short circuit at 1.0 V. J4 lands straight on GND/BAT and bypasses it: a wired pack brings
  its own BMS. ponytail: no balancing (protected cells don't balance either).
- Two NTCs on separate pins, so either or both can be fitted. TH1 (0603, assembled, beside U4) reads board
  temperature on PA6 through R28 (10k to 3V3); nothing reads it yet. TH2 (1206, DNP, back side beside the
  cell ends) is the cell NTC on U2's TS pin. With TH2 missing, TS sits at the R7/R8 bias (~85 % of REGN),
  which the charger reads as below 0 °C. The firmware sees TS_ADC (REG3F) above 83 % and sets `TS_IGNORE`
  (REG18 bit 0), so charging runs with no cell-temperature limits. Fit TH2 against a cell to get them back.

To do, from the v2 list:
- Balance the cells across `CELL_MID`, or at least let the MCU read it.
- Make recovery flashing button-only. Normal updates already go over USB DFU on J2 (`reboot-bootloader`,
  then `make flash`). J1 has no data lines. Two backups for firmware that can't reach the ROM:
  - Have the firmware check SW1 first thing at boot and jump to DFU if it's held. Optionally also wire
    PA14/BOOT0 to a pull-up (it's SWCLK too, so use a resistor, not a hard tie) and set nBOOT_SEL so a held
    pin forces the ROM. Check the details in AN2606/RM0444.
  - Replace the TP5–TP9 SWD pogo pads with a 1x5 0.1" row (3V3, GND, SWDIO, SWCLK, NRST) of staggered
    "locking" holes, so a loose header friction-fits while flashing. Keep it clear of BT1/BT2 on the back.
- Make J1 alone start the board, so flashing and bench work need no battery. On v2, J1 power-up with no
  battery leaves U2 in HIZ with the VSYS_SHORT flag (FAULT_FLAG_1 = 0x80): SYS stays under 2.2 V during the
  ramp. One suspect: R11 pulls `5V_EN` up, so U3 starts loading SYS as soon as 3V3 appears. Try a pull-down
  on `5V_EN` (the firmware turns the Pi rail on) and check SYS's start-up load against the datasheet **(verify)**.
- Put a normally-closed solder jumper (a cuttable trace) between BT2+ and `BAT`, so a build that uses J4
  can make the holder pads dead. Not a 0 Ω part: it carries the full battery current.
- Give SW1 a part JLC stocks and put its LCSC number in the BOM. The v2 boards came back without it.
- BQ25798 datasheet fixes found during bring-up: 1 nF from SDRV to GND, 100 Ω in series with BATP, and
  0.1 µF caps at VBUS, PMID and SYS.
- Keep the outline, mounting holes, USB-C x positions, LEDs, SW1 and J4 where v2 has them, so cases and
  cradles carry over. Only the USB-C depth changes (the 1 mm above).
