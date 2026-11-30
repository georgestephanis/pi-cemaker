# hw/ — generated UPS board: feasibility and design

This folder holds a board generator in the style of `power-monitor/hw`. `build.py` places the parts,
assigns nets, routes and pours. `schematic.py` derives the schematic from the board. `export.sh`
runs DRC, ERC, gerbers, BOM, pos and renders. Claims marked **(verify)** have not been checked
against a datasheet yet. Check them before ordering boards.

## What the board does

One USB-C cable goes from the UPS (J2) to the Pi's USB-C port. It carries 5.1 V power and USB 2.0
data. The RP2040 shows up on that link as a USB HID Power Device, which is the existing
`firmware/`. Over HID the Pi gets battery voltage, percent, charging, AC present and runtime.
NUT (`usbhid-ups`) and upower can read it, so the Pi can shut down cleanly.

```
J1 USB-C in ─ HUSB238 PD sink (asks 12 V) ─ VBUS
                                             │
                     BQ25798 buck-boost NVDC charger, I2C, 16-bit ADC
                       │ BAT                │ SYS (≈ VBAT, 6–8.6 V)
                 2S: J4 pack or BT1+BT2         ├─ TPS565208 5 A buck → +5V1 → J2 VBUS, CC Rp 10k (3 A)
                 protected cells            └─ MCP1703A LDO → +3V3 (always on) → RP2040, flash
RP2040 ── I2C ── BQ25798, HUSB238      RP2040 USB ── USBLC6 ── J2 D+/D-
GP15 → buck EN (10k pull-up to 3V3)   GP14 → Q1 → J3 Pi PWR_BTN
```

## Parts, one per function

| Function | Part | Why |
|---|---|---|
| PD sink | HUSB238 (WDFN-10), U1 | Resistor-set request. No firmware needed to get 9–12 V. I2C to read the contract. |
| Charger + power path | BQ25798 (VQFN-29), U2 | 3.6–24 V in, buck-boost, so 5 V-only adapters still charge 2S. NVDC SYS, so no ideal-diode OR and no switchover gap. Built-in ADC reads VBUS, IBUS, VBAT, IBAT, VSYS, TS, die temp. That replaces a fuel gauge (issue #19). |
| 5 V out | TPS565208 (SOT-23-6), U3 | 4.5–17 V in, 5 A sync buck. Plain buck works because SYS stays ≥ ~6 V (issue #8). |
| MCU | RP2040 + W25Q16 + 12 MHz crystal, U4/U6/Y1 | Same chip as the existing firmware (TinyUSB HID). |
| 3V3 | MCP1703A-3302 (SOT-23-3), U7 | 16 V in, 2 µA Iq. Runs from SYS, so it is always on. |
| USB ESD | USBLC6-2SC6, U5 | On J2 D+/D-. |
| Cells | **Either** 2 × Keystone 1042 18650 holders on the back (BT1/BT2) **or** J4, a JST VH 2-pin for a wired 2S pack with its own BMS | Fit one, never both: both would put two packs in parallel. Holders need **protected** cells. VH, not XH: a Pi 5 can pull ~4 A from the pack. |

The repo's `hardware/` docs list MP2762A, TPS55289, HY2120/HY2212 and TPS70933. This generator
uses the set above instead, and only this folder describes it. Pick one set before fab.

## The hard part: 5 A for a Pi 5

- A Pi 5 runs at full USB current only if the supply offers a **5 V / 5 A PDO**. Otherwise it caps
  USB peripherals at 600 mA. As a PD source, J2 would need a PD controller with a source policy
  (STM32G0 UCPD, TPS25750 or CH32X035). It would also need VCONN, and a 5 A e-marked cable.
  That is a v2 job.
- **v1 (this board):** J2 advertises Type-C Current @ 3 A (Rp 10 kΩ to 5 V on each CC). The buck
  can supply 5 A. On the Pi, set `usb_max_current_enable=1` in `config.txt` (and
  `PSU_MAX_CURRENT=5000` in the EEPROM config) to lift the 600 mA cap. A Pi 4 or 3 needs neither.
- Cable drop: 5 A through a 3 A, 0.2 Ω round-trip cable loses 1 V. Use a short 5 A cable. The buck
  sets 5.14 V (57.6k/10k on a 0.76 V reference) **(verify)** to leave some margin. That is the same
  idea as the official 5.1 V Pi supplies. The Pi flags under-voltage at about 4.63 V, so the cable
  gets about 0.5 V of drop, which is 0.1 Ω round-trip at 5 A. Don't go higher: USB allows 5.25 V at
  most, and 59k with 1 % parts could exceed that.
- J2 VBUS is always live, even with nothing plugged in. That breaks the Type-C rule for sources,
  and nothing here detects a sink. It is safe with a Pi on the cable. Upgrade: a load switch keyed off
  CC.

## Data link on the Pi

The Pi 5's USB-C port is a device port by default. To use it as the host for the UPS, add
`dtoverlay=dwc2,dr_mode=host` to `config.txt` (issue #6). Without that line the Pi still gets
power, but it can't see the UPS. Fallback: a USB-A to USB-C cable from the Pi's USB-A port to J2
for data only. The Pi's own USB-C then needs a separate power feed.

## Limits (deliberate, v1)

- **No on-board BMS and no balancing.** On J4, the pack's BMS does this. In the holders, use protected 18650s, which have a PCM inside the cell, of
  the same make and batch. The charger stops at 8.4 V for the pack, not per cell, so cells can
  drift. ponytail: add a 2S balancer (and a 2S protector such as HY2120) when cells come unmatched.
  KiCad's stock library has no 2S protector symbol.
- **No fuel gauge IC.** Firmware (STM32 build only so far) counts coulombs from BQ25798 IBAT and corrects to the open-circuit
  voltage at rest (`firmware/include/gauge.h`). Upgrade: MAX17205 class.
- **Shutdown threshold.** The buck has a maximum duty of about 85 %, so 5.1 V out needs SYS ≥ ~6.2 V
  under load. Intended: firmware asks the Pi to shut down at 3.3 V/cell loaded (6.6 V). Today it asserts ShutdownImminent at SoC ≤ 5 %, which on the RP2040's loaded-OCV table is about 6.2 V. BQ25798 VSYSMIN and
  the cell PCMs are the hardware backstops **(verify)**.
- **J1 D+/D- are not connected.** On BQ25798 they only run BC1.2 detection, which sizes the input
  limit for legacy 5 V chargers. HUSB238 reads Type-C current and PD instead. The BQ D+/D- pins float;
  check the datasheet allows that **(verify)**. The interleaved 0.5 mm-pitch A6/A7/B6/B7 pads can't be
  joined on two layers here.
- Input stays 12 V at most (VSET). The board is fine to 20 V **(verify the caps' ratings)**.

## Settings that need datasheet values (verify)

| Pin | On board | Sets |
|---|---|---|
| HUSB238 VSET / ISET | R1 / R2 to GND | Requested voltage (12 V) and current (3 A) |
| BQ25798 PROG | R4 to GND | 2S, 1.5 MHz power-up default. **The charge voltage at power-up depends on this.** |
| BQ25798 ILIM_HIZ | R5/R6 divider from REGN | Input current limit cap |
| BQ25798 TS | R7/R8 + TH1 (10k NTC on the back, at the cells' ends) | JEITA window. With a J4 pack it reads board temperature, not the cells'. |
| BQ25798 ACDRV1/2, SDRV | to GND / open | No input FETs, no ship FET |

Planned: firmware writes the full charge setup (VREG 8.4 V, ICHG, IINDPM, ADC enable) over I2C at boot.
Today only the STM32 build (`firmware/stm32/bq25798.c`) talks to the BQ25798, and it only turns the
watchdog off and enables IBAT and the ADC. The RP2040 build has no I2C driver yet. The pins only set safe power-up defaults.

## Pin map (RP2040)

| GPIO | Use |
|---|---|
| GP0 / GP1 | I2C0 SDA / SCL (BQ25798 0x6B, HUSB238 0x08), 4.7k pull-ups |
| GP2 | BQ25798 INT |
| GP14 | Pi PWR_BTN through Q1 (high = press) |
| GP15 | Buck EN. High = on. Hi-Z at reset with a 10k pull-up to 3V3, so the Pi stays powered (fail-on). 10k, not 100k: the pad's reset pull-down (~50–80k) would hold EN near 1.5 V against 100k. Firmware also disables that pull-down. |
| GP16–18 | LEDs D1–D3 (power, battery, fault) |
| GP19 | Button SW1 to GND |
| USB | J2 through USBLC6 and 27 Ω |

GP14–19 match `firmware/include/power_mgr.h`. Q1 (an N-FET) pulls PWR_BTN low when GP14 is high.
`power_mgr.c` already drives GP14 high for a press, so no firmware change is needed. The ADC pins
GP26–29 are unused, because telemetry comes over I2C. The RP2040 firmware still reads them, so it needs a BQ25798 driver before it reports real values on this board.

## MCU choice

The RP2040 stays for v1. It runs the existing TinyUSB HID firmware (plus the BQ25798 driver it still needs) and is cheap. Its
I2C covers the BQ25798 and HUSB238. Costs: it needs external flash (U6) and a crystal (Y1), and it
draws tens of mA awake. 3V3 comes from SYS, so that draw hits the pack only when mains is absent.
There is no sleep mode yet. Add dormant mode when on-battery drain matters.

| Option | Gain | Cost |
|---|---|---|
| RP2350 / RP2354 | Same Pico SDK family. RP2354 has flash in the package, which drops U6 **(verify availability)**. | New QFN package and pinout, an inductor for the core regulator, and a move to Pico SDK 2.x **(verify)**. Still needs the crystal. |
| STM32G0B1 | USB device plus two UCPD ports. One port could be the J1 PD sink, which replaces the HUSB238. The other could be a **J2 PD source with a 5 V / 5 A PDO**, which a Pi 5 needs for full USB current. | Port the firmware from TinyUSB-on-Pico to STM32 (done: `firmware/stm32/`). PD source policy firmware (not done). UCPD has no VCONN switch, so e-marker discovery for a 5 A cable needs two small P-FETs **(verify)**. |
| CH32X035 | USB device plus a PD PHY, at very low cost. | WCH toolchain. Thinner docs. |

v2 recommendation: STM32G0B1. Its UCPD ports do the PD protocol for "The hard part" above, but a
5 A Pi 5 link still needs VCONN switching and a 5 A e-marked cable. Until then, the RP2040 is the
low-risk choice. Per AGENTS.md §5, the claims in this table are unverified until checked against
datasheets (see #19).

## Layout

The board is 2-layer, 1 oz copper. Signals are 0.15 mm wide with 0.15 mm clearance, which the
0.4 mm-pitch QFNs need. JLC's minimum is 0.127/0.127. The router runs on a 0.1 mm grid. Power nets
get extra copper zones on F.Cu over their areas, and GND pours on both layers. The board is 100 × 58 mm.
The holders sit on the back, under the electronics. Their locating holes set where front parts can
go, and J4 sits below them so its pins don't land under a holder. Silk boxes label each block.
