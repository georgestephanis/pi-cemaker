# hw-v3/: Pi UPS board, v3 (draft) (STM32G0B1)

A 2S 18650 UPS for a Raspberry Pi. One USB-C cable from J2 to the Pi carries 5.14 V and USB data.
Over that link the STM32G0B1 reports battery voltage, percent, charging, input present and runtime as a
USB HID Power Device, and is meant to offer a 5 V / 5 A PD contract over J2. v1 lives in [`../hw/`](../hw/).
The STM32 firmware (`firmware/stm32/`) builds; its USB PD (UCPD) policy is not written yet. See [DESIGN.md](DESIGN.md) for the circuit, limits and open (verify) items.

Power it from **either** two 18650s (protected or not: U8 guards them) in the holders on the back (BT1, BT2, hand-fitted: they're DNP for assembly) **or** a wired 2S
pack with its own BMS on J4 (JST VH, also hand-fitted and DNP). Fit one, never both.

## Files

| File | What |
|---|---|
| `build.py` | Source of truth. Places parts, assigns nets, routes, pours GND, writes the board and BOM. |
| `schematic.py` | Writes `pi-ups-v3.kicad_sch` from the board and checks KiCad's netlist of it matches. |
| `export.sh` | Build, DRC, schematic, ERC, PDF, gerbers, drill, pos, zip, 3D renders, per-layer copper SVGs. Runs twice: the PCBA board, then `pi-ups-v3-kit` (`build.py kit`). |
| `pi-ups-v3.kicad_pcb`, `pi-ups-v3.kicad_pro`, `pi-ups-v3.kicad_sch`, `pi-ups-v3-bom.csv`, `pi-ups-v3-pos.csv`, `pi-ups-v3-gerbers.zip`, `render-top.png`, `render-bottom.png`, `pi-ups-v3-F_Cu.svg`, `pi-ups-v3-B_Cu.svg` | Generated. Don't hand-edit. |
| `pi-ups-v3-kit.*`, `pi-ups-v3-kit-*`, `render-kit-*.png` | The same outputs for the kit board. Don't hand-edit. |

## Kit board

`pi-ups-v3-kit` is for people who want to solder most of the board themselves. It has the same circuit and outline,
but most passives and the LEDs are 0805. The fab places only the fine-pitch ICs, the USB-C jacks and the 0603s near them.
Those are the parts listed in `pi-ups-v3-kit-pos.csv` and marked `fab` in the `Fit` column of `pi-ups-v3-kit-bom.csv`. You solder the `hand` lines.
Costs are in [docs/COST_ESTIMATE.md](../docs/COST_ESTIMATE.md).

## Build

```bash
hw-v3/export.sh
```

It needs KiCad 9 (`kicad-cli` on the PATH and KiCad's bundled Python, which has `pcbnew`). It stops on
any DRC error, unconnected item or ERC error. Routing takes a few minutes.

## Firmware side

`firmware/include/gauge.h` turns BQ25798 VBAT/IBAT readings into percent and runtime.
Test it with:

```bash
cc -O2 -Wall -Ifirmware/include -o /tmp/test_gauge firmware/tests/test_gauge.c && /tmp/test_gauge
```

Build and flash the firmware (needs `arm-none-eabi-gcc` and `dfu-util`):

```bash
cd firmware/stm32 && make deps && make && make flash
```

J6 on the bottom edge brings out 3V3, GND, a UART (PA2/PA3), I2C and four spare GPIO/ADC pins. J7 beside it brings out an external button input, the charger's INT and CE, and the 5 V enable. J3, J6 and J7 aren't fitted: solder on a header or wires. SWD is on test pads TP6–TP9. See DESIGN.md.

## Changes from v2

| | v2 | v3 |
|---|---|---|
| Top | ![v2 top](../hw-v2/render-top.png) | ![v3 top](render-top.png) |
| Bottom | ![v2 bottom](../hw-v2/render-bottom.png) | ![v3 bottom](render-bottom.png) |

Same circuit (plus 2S protection), outline, mounting holes and positions for the connectors, LEDs, SW1 and J4. What changed:

- **USB-C (J1, J2):** moved 1.5 mm outward, so the socket tip is about 1 mm proud of the board edge and the plug sits flush with the case wall.
- **2S protection (U8, Q4, Q5):** HY2120 and two back-to-back FETs in BT2's negative lead, so the holders take unprotected cells. J4 bypasses it. No balancing.
- **NTCs:** TH1 (fitted, next to the MCU) reads board temperature on PA6. TH2 (back, beside the cell ends, 1206, DNP) is an optional hand-fitted cell NTC on the charger's TS pin. Without TH2 the firmware sets `TS_IGNORE`, so charging runs with no cell-temperature limits.
- **C3, C5, C8:** flipped to their correct orientation.
- **Routing:** a reserved GND run under U4, a GND stub to J6 and a fixed BTST2 track to C10, so every net routes with the new placement.
- **Silkscreen:** each function block has its own outline (polygons where blocks touch, none overlapping), header pin labels sit over their holes, and the bottom carries the OSHW logo and the repo URL.
- **Licence:** hardware is CERN-OHL-S v2 (repo root `LICENSE`).
