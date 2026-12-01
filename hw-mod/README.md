# hw-mod/: hand-solderable Pi UPS kit

The [`hw/`](../hw/README.md) UPS rebuilt from off-the-shelf modules on a 2-layer carrier board. Every part is
through-hole or 1206, so it can be built with a soldering iron: no QFNs, no reflow, no PCBA.

- A Raspberry Pi Pico (or Pico 2) on headers.
- An Adafruit HUSB238 USB-C PD trigger, set to 12 V.
- A TP5100 2S charger on a screw terminal.
- An Adafruit INA238 for pack voltage and current.
- A Pololu D36V50F5 5 V / 5.5 A buck. Its output goes to a screw terminal (J6) that you wire to the Pi's GPIO 5V/GND.
- J4, a JST VH socket for a 2S pack that has its own BMS, and J3, the Pi 5 PWR_BTN header. Both are kept from `hw/`.

See [DESIGN.md](DESIGN.md) for the circuit, prices, differences from `hw/` and the firmware follow-ups.
**Check the D36V50F5 pin order against the module before soldering (verify).**

## Files

| File | What |
|---|---|
| `build.py` | Source of truth. Places parts and module footprints, assigns nets, routes, pours GND, writes the board, BOM and DRC rules. |
| `schematic.py` | Writes `pi-ups-mod.kicad_sch` from the board and checks that KiCad's netlist of it matches. |
| `export.sh` | Build, DRC, schematic, ERC, PDF, gerbers, drill, pos, zip, 3D renders, per-layer copper SVGs. |
| `pi-ups-mod.kicad_pcb`, `.kicad_pro`, `.kicad_dru`, `.kicad_sch`, `-bom.csv`, `-pos.csv`, `-gerbers.zip`, `-schematic.pdf`, `render-*.png`, `pi-ups-mod-*_Cu.svg` | Generated. Don't hand-edit. |

## Build

```bash
hw-mod/export.sh
```

This needs KiCad 9: `kicad-cli` on the PATH, plus KiCad's bundled Python, which has `pcbnew`. The script stops on
any DRC error, unconnected item or ERC error.

## Assembly order

1. Fit the low parts first: 1206 resistors and caps, then the diodes, TO-92s, LEDs, button and terminals.
2. Solder female headers for the Pico and the modules, so the modules can be swapped.
3. Configure the modules before fitting them:
   - On the HUSB238, cut the 5V jumper and bridge 12V. Then cut the 1A jumper for 3 A.
   - On the TP5100, bridge SET for 2S. For a Pi 5, remove one R100 to charge at 1 A.
4. Wire the TP5100 to J5: VIN, GND, BAT+ and BAT−. Then wire J6 to the Pi's GPIO pins 2/4 (5V) and 6 (GND).
5. Check polarity before connecting the Pi.
6. On the Pi, set `usb_max_current_enable=1` in `config.txt`.
