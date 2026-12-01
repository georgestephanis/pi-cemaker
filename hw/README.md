# hw/: Pi UPS board

A 2S 18650 UPS for a Raspberry Pi. One USB-C cable from J2 to the Pi carries 5.14 V and USB data.
Over that link the RP2040 reports battery voltage, percent, charging, input present and runtime as a
USB HID Power Device. See [DESIGN.md](DESIGN.md) for the circuit, limits and open (verify) items.

Power it from **either** two protected 18650s in the holders on the back (BT1, BT2, hand-fitted: they're DNP for assembly) **or** a wired 2S
pack with its own BMS on J4 (JST VH). Fit one, never both.

## Files

| File | What |
|---|---|
| `build.py` | Source of truth. Places parts, assigns nets, routes, pours GND, writes the board and BOM. |
| `schematic.py` | Writes `pi-ups.kicad_sch` from the board and checks KiCad's netlist of it matches. |
| `export.sh` | Build, DRC, schematic, ERC, PDF, gerbers, drill, pos, zip, 3D renders, per-layer copper SVGs. |
| `pi-ups.kicad_pcb`, `pi-ups.kicad_pro`, `pi-ups.kicad_sch`, `pi-ups-bom.csv`, `pi-ups-pos.csv`, `pi-ups-gerbers.zip`, `render-top.png`, `render-bottom.png`, `pi-ups-F_Cu.svg`, `pi-ups-B_Cu.svg` | Generated. Don't hand-edit. |

## Build

```bash
hw/export.sh
```

It needs KiCad 9 (`kicad-cli` on the PATH and KiCad's bundled Python, which has `pcbnew`). It stops on
any DRC error, unconnected item or ERC error. Routing takes a few minutes.

## Firmware side

`firmware/include/gauge.h` turns BQ25798 VBAT/IBAT readings into percent and runtime.
Both builds use it, fed by the shared BQ25798 driver (`firmware/src/bq25798.c`, I2C0 on GP0/GP1 here).
Test it with:

```bash
cc -O2 -Wall -Ifirmware/include -o /tmp/test_gauge firmware/tests/test_gauge.c && /tmp/test_gauge
```
