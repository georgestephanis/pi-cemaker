# hw-mod/ — hand-solderable module kit: design

The same UPS as [`hw/`](../hw/DESIGN.md), built from off-the-shelf modules on a 2-layer carrier board.
Every part is through-hole or 1206, so an ordinary soldering iron is enough. No QFNs, no reflow, no PCBA.
`build.py` generates the board the same way as `hw/` (place, assign nets, route, pour). `schematic.py`
derives the schematic. `export.sh` runs DRC, ERC, gerbers, BOM, pos and renders.
Claims marked **(verify)** have not been checked against the part in hand yet.

## Variants

`build.py` makes two boards from one layout. Everything except the three modules below is shared: the Pico,
TP5100 on J5, diode-OR, Pico supply, Q1/Q2, ADC dividers, LEDs, J3, J4 and J6.

| | **pro**: `pi-ups-mod` (`build.py`) | **budget**: `pi-ups-mod-budget` (`build.py budget`) |
|---|---|---|
| USB-C PD trigger | M1 Adafruit HUSB238 footprint, I2C contract readout | J1 "12V IN" terminal: any 12 V trigger (CH224K, IP2721, under $1) or a 12 V barrel supply |
| Pack monitor | M2 Adafruit INA238 footprint, 15 mΩ shunt | J7 (IN+, IN−, VBUS) + J8 (VCC, GND, SCL, SDA) to a generic INA226 board. **Fit a 10 mΩ shunt:** the common R100 tops out at 0.8 A. Solder the J7 wires to the shunt pads: up to ~4 A is too much for the module's header pins. R11/R12 (4.7k) pull up I2C; leave them off if the module has its own |
| 5 V buck | M4 Pololu D36V50F5, 5.5–50 V in | J9 (VIN, GND, VOUT, EN) to a Mini560 Pro 5 V / 5 A. R10 (100k to the Pico's 5 V) holds EN high in case the module has no pull-up **(verify EN polarity: high or open = run)** |
| Battery runtime | Down to ~6.6 V cutoff | Mini560 needs ~2 V headroom; with D2's ~0.5 V drop it sags below ~7.5 V on the pack, where a 2S pack under load still holds roughly 40–50 %. Cut off at ~7.5 V: about a third to half less runtime **(verify)** |
| Modules, per board | ~$65 | ~$8 |

The budget board takes the generic modules on short wires because their pinouts vary by seller. Any buck with an
active-high or open-on EN fits J9: a Pololu D36V50F5 there gives budget wiring with pro runtime.

The sections below describe the pro board; on budget read J1/J7/J8/J9 for M1/M2/M4.

## What the board does

```
USB-C PD charger ─ M1 HUSB238 (jumper: 12 V) ─ VIN ─┬─ D1 SB560 ─┐
                                                   └─ J5 → TP5100 2S charger (off-board, 4 wires) ─ BAT
J4 2S pack (own BMS) ─ PACK ─ M2 INA238 shunt ─ BAT ─── D2 SB560 ─┴─ VBUCK ─┬─ M4 Pololu D36V50F5 5 V buck ─ +5V ─ J6 → Pi GPIO 5V/GND
                                                                         └─ U1 L78L05 ─ D3 ─ Pico VSYS
Pico ── I2C (GP0/GP1) ── M2 INA238 (0x40), M1 HUSB238 (0x08)
Pico micro-USB ── cable ── Pi USB-A: HID Power Device + CDC, as on hw/
GP15 → Q1 → buck EN (pull low = Pi off)     GP14 → Q2 → J3 Pi PWR_BTN
GP27 ← VIN/7.67 divider   GP28 ← +5V/2 divider   GP16–18 LEDs   GP19 button
```

Mains wins the diode-OR: 12 V minus a diode beats the pack's 8.4 V, so the pack carries no load while
the TP5100 charges it and it terminates normally. When PD drops, D2 takes over with no switchover gap
(the buck's input caps ride through the diode handover).

## Modules and parts

| Ref | Part | Price (1 / 100) | Notes |
|---|---|---|---|
| A1 | Raspberry Pi Pico or Pico 2 on 2×20 headers | $4 / $5 | Pico W also fits: the footprint keeps its antenna area clear of copper. |
| M1 | Adafruit HUSB238 USB-C PD trigger, #5807 | $5.95 | It ships with the 5V and 1A jumpers closed: **cut 5V and bridge 12V; cut 1A** (both current jumpers open = 3 A). I2C at 0x08 reads the contract, as on `hw/`. |
| M2 | Adafruit INA238 power monitor, #6349 | $10.95 / $8.76 | 15 mΩ shunt, high side on the pack. I2C at 0x40. The INA228 (#5832, $14.95) is the same PCB and pinout, with an energy/charge accumulator. |
| M4 | Pololu D36V50F5, 5 V 5.5 A buck, #4091 | $44.95 | 5.5–50 V in. EN has a 100k pull-up to VIN, so it is on unless Q1 pulls it low. **Pin order: check against the module's silkscreen before soldering (verify).** The HUSB238 and INA238 header orders are also unconfirmed **(verify)**. The board puts VOUT, GND, GND, VIN, VRP along both rows and EN/PG at the end. |
| J5 + TP5100 | TP5100 2S Li-ion charger module, wired to a 4-way screw terminal | ~$1–2 | Bridge the SET pads for 2S (8.4 V). Needs ≥ 9 V in. 2 A as shipped; remove one of the two R100 sense resistors for 1 A. The pinout varies by seller, so it hangs on four short wires (VIN, GND, BAT+, BAT−). |
| D1, D2 | SB560, 5 A 60 V Schottky, DO-201AD | $0.30 each | Diode-OR into the buck. |
| U1, D3 | L78L05 (TO-92) + 1N5819 | $0.30 | The Pico's own 5 V, from VBUCK, so it stays up while the Pi's buck is off. |
| Q1, Q2 | 2N7000, TO-92, with 100k gate pull-downs | $0.20 | Buck EN and Pi PWR_BTN. Both off at reset. |
| J4 | JST VH 2-pin, 2S pack with its own BMS | $0.30 | Same as `hw/` J4. VH (10 A), not XH (3 A). |
| J3 | 1×2 header to the Pi 5 PWR_BTN pads | $0.10 | Same as `hw/` J3. |
| J6 | 2-way 5.08 mm screw terminal → Pi GPIO pins 2/4 (5V) and 6 (GND) | $0.50 | See "5 V to the Pi" below. |
| | 1206 resistors and caps, 3 mm LEDs, 6 mm button | ~$1 | |

Rough total: **~$75 per board** at single-unit prices, most of it the Pololu buck.
`docs/COST_ESTIMATE.md` has the 5- and 100-board numbers.

## What changes versus `hw/`

| | `hw/` | `hw-mod/` |
|---|---|---|
| Charger | BQ25798 buck-boost NVDC: charges from 5–24 V, I2C-programmable current, termination, JEITA via TS, power-path | TP5100 2S linear-ish buck: fixed 8.4 V, 1 or 2 A by resistor, **needs ≥ 9 V in**, no I2C, no NTC, no charge enable. A 5 V-only PD charger runs the Pi from the pack and never charges it. |
| Power path | NVDC SYS, no diodes | Diode-OR, D1/D2. ~0.45 V drop and ~2 W in D2 at 5 A out on battery. |
| Cells | J4 pack **or** 18650 holders | J4 pack only. No on-board BMS: the pack's own BMS is the only protection. |
| Telemetry | BQ25798 ADC: VBUS, IBUS, VBAT, IBAT, VSYS, TS, die temp, charge state | INA238: pack voltage, signed pack current, power, die temp. Pico ADC: VIN (GP27) and +5V (GP28). No charge state: infer it from the current sign. |
| 5 V to the Pi | USB-C J2, with data on the same cable | Screw terminal to the GPIO 5V pins; data over the Pico's micro-USB |
| MCU | Bare RP2040 + flash + crystal | Pico or Pico 2 module |
| Pico supply | MCP1703A from SYS | L78L05 from VBUCK + D3 into VSYS |

## Battery telemetry

- **Pack voltage:** INA238 VBUS, tied to IN+ (the pack) by the module's VBUS jumper, closed by default. The board leaves the VBUS pin open. 3.125 mV/LSB, 0–85 V.
- **Pack current:** the shunt sits between J4+ (VIN+) and BAT (VIN−). Positive = pack discharging into
  the diode-OR; negative = TP5100 charging it. With 15 mΩ and ADCRANGE=0 (±163.84 mV) the range is ±10.9 A.
  Set SHUNT_CAL for the chosen current LSB (datasheet eq. 2).
- **Input present:** GP27 reads VIN through 100k/15k: 12 V → 1.57 V, 5 V → 0.65 V. That also tells a
  12 V contract from a 5 V fallback (no charging). The HUSB238 status register says the same over I2C.
- **5 V rail:** GP28 reads +5V through 100k/100k, to confirm the buck is on.
- **Percent and runtime:** the existing `firmware/include/gauge.h` coulomb counter, fed from INA238
  current instead of BQ25798 IBAT. With the INA228 the chip accumulates charge itself.

## Firmware impact (follow-ups, not in this PR)

1. **New sensor driver:** replace the BQ25798 driver with an INA238 (or INA228) driver on I2C0
   (GP0/GP1, 0x40): configure ADCRANGE and SHUNT_CAL, read VBUS, CURRENT, POWER, DIETEMP.
2. **Charge state:** derive charging / discharging / full from the current sign and pack voltage
   (full ≈ 8.4 V with current tapering under ~100 mA). No "charger fault" source exists.
3. **GP15 is inverted.** Here high = buck **off** (Q1 pulls EN low). The 100k pull-down keeps the Pi
   powered through reset and with an unflashed Pico (fail-on). `power_mgr.c` drives it the other way for `hw/`,
   so it needs a per-board polarity.
4. **AC present:** read from GP27 (ADC1), threshold ~9 V, instead of BQ25798 VBUS.
5. **Low-battery cutoff:** shut the Pi down at ~6.6 V on the pack. Below ~6 V the buck runs out of headroom
   (pack − 0.45 V diode − dropout).
6. **Budget board:** an INA226 driver instead (0x40, 2.5 µV shunt / 1.25 mV bus LSB, CALIBRATION for 10 mΩ),
   no HUSB238 on the bus, and the cutoff at ~7.5 V. Same pins otherwise.
7. **Pico 2 (RP2350):** needs its own build target (`PICO_BOARD=pico2`). The pin map is the same.
8. GP14 (PWR_BTN, high = press), GP16–18 (LEDs) and GP19 (button) match `hw/` and need no change.

## Pin map (Pico)

| Pin | GPIO | Use |
|---|---|---|
| 1, 2 | GP0, GP1 | I2C0 SDA, SCL. The pull-ups (10k) are on the INA238 module (budget: R11/R12 on the board); the HUSB238 has none. Check that an unpowered HUSB238 (no USB-C in) doesn't clamp the bus **(verify)**. |
| 19 | GP14 | Q2 → J3 Pi PWR_BTN (high = press), 100k pull-down |
| 20 | GP15 | Q1 → buck EN (high = Pi 5 V off), 100k pull-down |
| 21, 22, 24 | GP16, GP17, GP18 | LEDs through 1k |
| 25 | GP19 | Button to GND (use the internal pull-up) |
| 32 | GP27 / ADC1 | VIN / 7.67 |
| 34 | GP28 / ADC2 | +5V / 2 |
| 36 | 3V3 | Powers the INA238 module |
| 39 | VSYS | From U1 through D3 |
| 40 | VBUS | Not connected. The Pi's USB powers the Pico through its own VBUS diode. |

## 5 V to the Pi

J6 goes to the GPIO header (pins 2/4 = 5V, 6 = GND). That bypasses the Pi's USB-C input, so
**check polarity before power-on**. A Pi 5 can't negotiate 5 A this way: set `usb_max_current_enable=1`
in `config.txt` (and `PSU_MAX_CURRENT=5000` in the EEPROM config). All the USB-C breakout boards checked
for a USB-C output had Rd fitted (sink-only) and were rated ≤ 1.5 A, so the terminal is the honest option.

## Limits and follow-ups

- **No fuse** on the pack or the input. Add an inline blade fuse in the J4 lead (~7.5 A).
- **No charge enable:** the TP5100 charges whenever VIN ≥ 9 V. The Pico can't stop it.
- **No NTC:** the TP5100 module has no TS input wired; rely on the pack's BMS for temperature.
- **Power budget:** a 12 V / 3 A contract is 36 W. A busy Pi 5 (~27 W in) plus D1 (~1 W) plus a 1 A charge
  (~10 W) is ~38 W, so it is marginal at peak even with the TP5100 at 1 A (2 A adds another ~10 W). A 15 V
  contract (45 W) has room: the input divider handles up to 20 V (2.6 V at GP27). Check the HUSB238 jumper options for 15 V.
- **Standby drain:** the L78L05 and Pico draw ~30 mA from the pack while the Pi is off, about 0.25 W.
- **Board size:** pro is 110 × 64 mm, just over the 100 × 100 mm budget tier at most fabs. Budget is 100 × 64 mm, inside it.
- **D36V50F5 pin order (verify)** before the first order.

## Layout

110 × 64 mm (budget: 100 × 64 mm, with the right-hand column moved 10 mm left), 2 layers, M2.5 holes in the corners. Pico on the left with its USB at the top edge.
PD and battery modules along the top, the diode-OR and buck in the middle and bottom right, the Pi
outputs (J6, J3) and the Pico's supply on the right edge. Power nets route at 1.8 mm and neck down at
1206 pads. GND is poured on both layers and stitched. Every module footprint and the J5/J6 terminals have their pin names in silk.
