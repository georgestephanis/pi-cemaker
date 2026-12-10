# hw/: Pi UPS board, v1 (RP2040) (EOL)

**End of life:** never fabricated and not maintained. Use [`../hw-v3/`](../hw-v3/) (or [`../hw-v2/`](../hw-v2/)). The RP2040 firmware stays because [`../hw-mod/`](../hw-mod/) runs it on a Pico.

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
| `export.sh` | Build, DRC, schematic, ERC, PDF, gerbers, drill, pos, zip, 3D renders, per-layer copper SVGs. Runs twice: the PCBA board, then `pi-ups-kit` (`build.py kit`). |
| `pi-ups.kicad_pcb`, `pi-ups.kicad_pro`, `pi-ups.kicad_sch`, `pi-ups-bom.csv`, `pi-ups-pos.csv`, `pi-ups-gerbers.zip`, `render-top.png`, `render-bottom.png`, `pi-ups-F_Cu.svg`, `pi-ups-B_Cu.svg` | Generated. Don't hand-edit. |
| `pi-ups-kit.*`, `pi-ups-kit-*`, `render-kit-*.png` | The same outputs for the kit board. Don't hand-edit. |

## Kit board (EOL)

**End of life:** a failed experiment, never built and not maintained. hw-v3 has no kit variant.

`pi-ups-kit` is for people who want to solder most of the board themselves. It has the same circuit and outline,
but most passives and the LEDs are 0805. The fab places only the fine-pitch ICs, the USB-C jacks, the crystal and the 0603s beside them.
Those are the parts listed in `pi-ups-kit-pos.csv` and marked `fab` in the `Fit` column of `pi-ups-kit-bom.csv`. You solder the `hand` lines.
Costs are in [docs/COST_ESTIMATE.md](../docs/COST_ESTIMATE.md).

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
