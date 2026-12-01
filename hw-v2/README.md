# hw-v2/: Pi UPS board, v2 (STM32G0B1)

A 2S 18650 UPS for a Raspberry Pi. One USB-C cable from J2 to the Pi carries 5.14 V and USB data.
Over that link the STM32G0B1 reports battery voltage, percent, charging, input present and runtime as a
USB HID Power Device, and is meant to offer a 5 V / 5 A PD contract over J2. v1 lives in [`../hw/`](../hw/).
The STM32 firmware (`firmware/stm32/`) builds; its USB PD (UCPD) policy is not written yet. See [DESIGN.md](DESIGN.md) for the circuit, limits and open (verify) items.

Power it from **either** two protected 18650s in the holders on the back (BT1, BT2, hand-fitted: they're DNP for assembly) **or** a wired 2S
pack with its own BMS on J4 (JST VH). Fit one, never both.

## Files

| File | What |
|---|---|
| `build.py` | Source of truth. Places parts, assigns nets, routes, pours GND, writes the board and BOM. |
| `schematic.py` | Writes `pi-ups-v2.kicad_sch` from the board and checks KiCad's netlist of it matches. |
| `export.sh` | Build, DRC, schematic, ERC, PDF, gerbers, drill, pos, zip, 3D renders, per-layer copper SVGs. |
| `pi-ups-v2.kicad_pcb`, `pi-ups-v2.kicad_pro`, `pi-ups-v2.kicad_sch`, `pi-ups-v2-bom.csv`, `pi-ups-v2-pos.csv`, `pi-ups-v2-gerbers.zip`, `render-top.png`, `render-bottom.png`, `pi-ups-v2-F_Cu.svg`, `pi-ups-v2-B_Cu.svg` | Generated. Don't hand-edit. |

## Build

```bash
hw-v2/export.sh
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

J6 on the bottom edge brings out 3V3, GND, a UART (PA2/PA3), I2C and four spare GPIO/ADC pins. SWD is on test pads TP6–TP9. See DESIGN.md.
