# hw-mod/: hand-solderable Pi UPS kit

The [`hw/`](../hw/README.md) UPS rebuilt from off-the-shelf modules on a 2-layer carrier board. Every part is
through-hole or 1206, so it can be built with a soldering iron: no QFNs, no reflow, no PCBA.

- A Raspberry Pi Pico (or Pico 2) on headers.
- An Adafruit HUSB238 USB-C PD trigger, set to 12 V.
- A TP5100 2S charger on a screw terminal.
- An Adafruit INA238 for pack voltage and current.
- A Pololu D36V50F5 5 V / 5.5 A buck. Its output goes to a screw terminal (J6) that you wire to the Pi's GPIO 5V/GND.
- J4, a JST VH socket for a 2S pack that has its own BMS, and J3, the Pi 5 PWR_BTN header. Both are kept from `hw/`.

That is the **pro** board, `pi-ups-mod`. The **budget** board, `pi-ups-mod-budget`, has the same layout but
replaces the three Adafruit/Pololu modules with screw terminals for generic ones wired on short leads: any
12 V USB-C trigger (J1), an INA226 with a 10 mΩ shunt (J7, J8) and a Mini560 Pro 5 V buck (J9). Its modules
cost about $8 instead of about $65, at roughly a third to half less battery runtime. See DESIGN.md, "Variants".

See [DESIGN.md](DESIGN.md) for the circuit, prices, differences from `hw/` and the firmware follow-ups.
**Check the D36V50F5 pin order against the module before soldering (verify).**

## Files

| File | What |
|---|---|
| `build.py` | Source of truth. Places parts and module footprints, assigns nets, routes, pours GND, writes the board, BOM and DRC rules. |
| `schematic.py` | Writes `pi-ups-mod{,-budget}.kicad_sch` from the board and checks that KiCad's netlist of it matches. |
| `export.sh` | Build, DRC, schematic, ERC, PDF, gerbers, drill, pos, zip, 3D renders, per-layer copper SVGs. |
| `pi-ups-mod{,-budget}.kicad_pcb`, `.kicad_pro`, `.kicad_dru`, `.kicad_sch`, `-bom.csv`, `-pos.csv`, `-gerbers.zip`, `-schematic.pdf`, `render{,-budget}-*.png`, `*_Cu.svg` | Generated. Don't hand-edit. |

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

**Budget board:** wire the modules instead of plugging them in (step 2), and set them up first:
- Trigger: set it to 12 V (solder jumper or resistor, per the seller) and check with a meter before wiring J1.
- INA226: check it has a 10 mΩ (R010) shunt; swap in a 2512 10 mΩ resistor if it came with R100.
  If the board links VBUS to IN+ (jumper or trace), cut it: J7 ties VBUS to IN−, and the link would short the shunt.
  Solder the J7 wires to the shunt pads (the header pins can't carry ~4 A), and VCC/GND/SCL/SDA to J8 by the module's labels.
  If the module has its own I2C pull-ups, leave R11/R12 off.
- Buck: set or check 5.1 V out before wiring J9, then wire VIN, GND, VOUT and EN.
