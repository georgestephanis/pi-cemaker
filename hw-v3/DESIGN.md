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
   VBUS ── BQ25798 buck-boost NVDC charger ── SYS ─┬─ TPS565208 → +5V1 → J2 VBUS (EN = PB12, 10k pull-down)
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
| — | J5, J6, J7 headers (DNP), TP1–TP4 | SWD on J5; UART, I2C and spare GPIO on J6; button, charger INT/CE, buck EN on J7. Test pads on VBUS, SYS, BAT and +5V. |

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
| 10 | NRST | C19 100n, J5 |
| 11, 12, 15, 16 | PA0, PA1, PA4, PA5 | J6 spare GPIO / ADC |
| 13, 14 | PA2, PA3 | J6 UART: USART2 TX / RX |
| 19–21 | PB0–PB2 | LEDs D1–D3 (power, battery, fault) |
| 22 | PB10 | Button SW1 to GND (internal pull-up) |
| 23 | PB11 | Q1 → J3 Pi PWR_BTN (high = press) |
| 24 | PB12 | Buck EN. 10k pull-down; the firmware drives it high at boot |
| 28, 29 / 27, 32 | PA8 + PA9 / PB15 + PA10 | J1 CC1 / CC2: UCPD1_CC1 + DBCC1, UCPD1_CC2 + DBCC2 |
| 33, 34 | PA11, PA12 | USB DM / DP to J2 through USBLC6. Default mapping: leave SYSCFG PA11_RMP/PA12_RMP clear, or PA9/PA10 (DBCC) take these pins |
| 35, 36 | PA13, PA14 | SWDIO, SWCLK (J5). PA14 is also BOOT0 |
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
- **EN** is the 5 V buck enable (PB12, 10k pull-down). The firmware drives it high at boot, so pulling it low
  fights the MCU: use a switch or a hard pull to drop the Pi's 5 V.

## Status block (bottom edge, optional)

D1–D3 and SW1 sit on the bottom edge, so a case slot or light pipe can show the LEDs and reach the button.
The block is optional. If you leave off D1–D3, R22–R24 and SW1, the board works the same: the LED pins drive
nothing, and PB10's internal pull-up reads the missing button as never pressed. The Pi still gets state over USB,
and BTN on J7 takes a case-mounted button. The parts stay fitted by default: they cost a few cents and they're the
only sign of life during bring-up. Delete their lines from the BOM and pos file to order a board without them.

Hold SW1 while powering up to land in the STM32's USB DFU ROM on J2, whatever the app is doing.
A press of SW1 is a press of the Pi's power button: the firmware sends one 500 ms `PWR_BTN` pulse through Q1
and J3 (wire J3 to the Pi 5's power-button pad). Off, that boots the Pi; running, it asks the Pi to shut down.

J3, J5, J6 and J7 are do-not-place: they're off the PCBA BOM and pos file. Solder on a header, or solder wires straight
to the holes.

SWD is on J5, a 1x5 0.1" row on the bottom edge (pin 1 +3V3, GND, SWDIO, SWCLK, NRST). Its holes are
staggered ±0.127 mm, so a loose header friction-fits while you flash and no soldering is needed. Wire it to an
ST-Link or a Pi running OpenOCD. It sits below the holders, where its THT pins don't hit them.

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
- Recovery flashing without a battery or a working app. Normal updates still go over USB DFU on J2
  (`reboot-bootloader`, then `make flash`). Backups:
  - The firmware reads SW1 (PB10) at the end of `board_init()` and jumps to the ROM DFU if it's held.
    ponytail: no BOOT0 pull-up / nBOOT_SEL. Add one if firmware ever dies before `board_init()`.
  - J5 replaces the TP5–TP9 SWD pads (see above).
- J1 alone starts the board. R11 now pulls `5V_EN` down, so U3 doesn't load SYS while U2 ramps it; the
  firmware drives PB12 high once it runs. **(verify)** the TPS565208's EN pull-up current against 10k, and that
  this clears v2's no-battery VSYS_SHORT/HIZ.
- JP1, a normally-closed solder jumper (bridged by a trace), joins the holder positive (`BAT_HOLDER`, BT1 +)
  to `BAT`. Cut it on a J4 build to make the holder pads dead. R25 (the BMS supply) sits on the holder side.
- SW1 is the XKB TS-1187A-B-A-B, LCSC C318884 **(verify JLC stock)**. The BOM has an LCSC column now.
- BQ25798 datasheet fixes: C29 1 nF 50 V from SDRV to GND (no ship FET), R29 100 Ω from BATP to BAT, and
  100 nF at VBUS (C30), PMID (C31) and SYS (C32) next to their pins.
- Two NTCs on separate pins, so either or both can be fitted. TH1 (0603, assembled, beside U4) reads board
  temperature on PA6 through R28 (10k to 3V3); nothing reads it yet. TH2 (1206, DNP, back side beside the
  cell ends) is the cell NTC on U2's TS pin. With TH2 missing, TS sits at the R7/R8 bias (~85 % of REGN),
  which the charger reads as below 0 °C. The firmware sees TS_ADC (REG3F) above 83 % and sets `TS_IGNORE`
  (REG18 bit 0), so charging runs with no cell-temperature limits. Fit TH2 against a cell to get them back.

To do:
- Balance the cells across `CELL_MID`, or at least let the MCU read it.
- Keep the charger's heat off the cells: put U2 and its inductor at the far end of the board from the cell
  holders, with a slot (and a wall in the case) between them. A heatsink on U2 would only soak up some of it.
- Ship mode, so an idle board stops draining the cells. Today, with no input and no Pi, SYS still feeds the LDO,
  the MCU and the buck (PR #76 only turns off the LEDs and idles the MCU). The BQ25798 can cut the battery, but
  only through an external ship FET on SDRV: without one, SDRV_CTRL changes nothing on the battery path
  (datasheet 7.3.12). The plan:
  - Hardware: an N-FET between `BAT` and U2's BAT pins, gate on SDRV, in place of C29. Follow datasheet
    Figure 7-15 for its orientation and for which side BATP senses **(verify)**. It carries the whole battery
    current (~4.5 A at 6 V for a Pi 5 drawing 25 W), so pick a few-mΩ part like Q4/Q5. Put it on the U2 side of
    J4 and JP1 so both battery paths are cut.
  - Firmware: after N minutes idle (no J1 input, nothing on J2), and on a new CLI `ship` command, write
    REG0x11 SDRV_CTRL = 01 (shutdown mode). The ship FET opens, SYS collapses, and the MCU goes with it.
    Plugging in J1 wakes the charger, closes the FET and boots the board. Shutdown mode draws 0.5 µA typ
    (`ISD_BAT`), against 17 µA for the charger alone in battery-only mode, plus the LDO, MCU and buck.
    Only do this on boards with the FET: on v2 and early v3 it would shut the charger off without
    removing the load.
  - Wake on SW1 too, if wanted: use ship mode (SDRV_CTRL = 10, 11 µA typ) and wire QON to SW1 through a
    diode, so a press pulls QON low without back-driving PB10. Hold time is `tSM_EXIT`: 1 s, or 15 ms with
    `WKUP_DLY`. Make sure that press doesn't also trip the SW1-at-boot DFU check. ponytail: J1-only wake to
    start; QON stays open.
  - SoC: the MCU loses its gauge state, so it restarts from the voltage curve, as it does after a reset.

The outline, mounting holes, USB-C x positions, LEDs, SW1 and J4 stay where v2 has them, so cases and cradles
carry over. Only the USB-C depth changes (the 1 mm above).
