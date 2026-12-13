# Pi-cemaker user manual

Pi-cemaker is a UPS for a Raspberry Pi 5. It sits between a USB-C power adapter and the Pi, keeps the Pi running from
two 18650 cells (2S) when mains power fails, and tells the Pi about the battery over USB.

This manual covers the current board, **hw-v2** (STM32G0B1). Notes on the older RP2040 board (`hw/`) are at the end.

> **Prototype hardware.** Pi-cemaker is a work in progress and is not for sale. Items marked *(untested)* haven't been
> checked on a real board yet. Lithium cells can catch fire: never leave a prototype charging unattended.

## Contents

1. [Before you start](#before-you-start)
2. [Connectors](#connectors)
3. [Batteries](#batteries)
4. [First power-up](#first-power-up)
5. [Status LEDs and button](#status-leds-and-button)
6. [Connecting the Pi](#connecting-the-pi)
7. [What happens during a power cut](#what-happens-during-a-power-cut)
8. [Serial console](#serial-console)
9. [Updating the firmware](#updating-the-firmware)
10. [Troubleshooting](#troubleshooting)
11. [Specifications and limits](#specifications-and-limits)
12. [The v1 board (hw/)](#the-v1-board-hw)

## Before you start

You need:

- A Pi-cemaker hw-v2 board with firmware flashed (see [Updating the firmware](#updating-the-firmware)).
- **A battery.** Either two protected 18650 cells in the holders on the back, or a 2S pack with its own BMS on J4.
  The board won't start from USB power alone: see [First power-up](#first-power-up).
- A USB-C power adapter for J1. 5 V works today. Higher PD voltages need firmware that isn't written yet.
- A USB-C cable from J2 to the Pi's power port. It needs data lines (not a charge-only cable) for the Pi to see the UPS.
- Optional: a 2-wire lead from J3 to the Pi 5's power-button header, so the UPS can wake the Pi.

## Connectors

| Ref | What | Notes |
|---|---|---|
| J1 | USB-C power in | From your adapter. |
| J2 | USB-C out to the Pi | 5.14 V plus USB data (the UPS shows up as a USB battery). |
| J3 | Pi power button (2-pin, 2.54 mm) | Wire to the Pi 5's 2-pin power-button header. Not fitted: solder a header or wires. |
| J4 | 2S battery pack (JST VH, 2-pin) | **Pin 1 = GND, pin 2 = BAT+.** Pin 1 is the square pad, nearer the bottom-left corner. |
| BT1, BT2 | 18650 holders (back of the board) | Hand-fitted. Use these **or** J4, never both. |
| J6 | Expansion (1×10, not fitted) | +3V3, GND, UART TX/RX, I²C SCL/SDA, four spare GPIO/ADC. 3.3 V logic. |
| J7 | Hack header (1×5, not fitted) | GND, BTN, charger INT, charger CE, 5 V enable. See [hw-v2/DESIGN.md](../hw-v2/DESIGN.md). |
| TP1–TP5 | Test pads | VBUS, SYS, BAT, +5V, +3V3. |
| TP6–TP9 | SWD pads | GND, SWDIO, SWCLK, NRST. |

## Batteries

- **Fit one battery source only:** the holders or J4, never both.
- **Holders:** use two *protected* 18650 cells (with a protection circuit inside the cell) of the same make, model and
  batch, at the same charge. The board has no BMS and no cell balancing. It charges the pair to 8.2 V in total (4.1 V a cell, for longer cell life), so
  mismatched cells drift apart.
- **Check the orientation.** A cell in backwards shorts the other cell. The holders have no reverse-polarity protection.
- **J4 pack:** use a 2S pack with its own BMS. Check the polarity with a meter before you plug it in: pin 1 is GND
  and should beep through to the shell of J1's USB-C connector. A reversed pack destroys the charger chip.
- The temperature sensor on the board measures the board, not the cells. A J4 pack's BMS is its only cell
  temperature protection.

## First power-up

**Always connect the battery first, then plug in J1.**

1. Connect the battery (holders or J4). The board starts from the battery alone: the green LED comes on and the amber
   LED blinks slowly.
2. Plug your adapter into J1. The charger takes over and starts charging.
3. Connect J2 to the Pi.

> **Caveat: the board does not start without a battery.** If J1 is plugged in with no battery attached, the board stays
> dark: no LEDs and no 5 V out. With nothing on the battery side, the system rail rises too slowly at power-up. The
> charger (BQ25798) treats that as a short on its output and switches itself off. Unplugging and replugging J1 doesn't help.
> Connect a battery and replug J1.
>
> For bench work with no battery: you can restart the charger over I²C by clearing its off (HIZ) bit (setting `EN_HIZ`,
> bit 2 of register `0x0F`, to 1 and back to 0). But the charger's own output powers the MCU, so this needs the MCU
> powered another way, such as 3.3 V from a debug probe on TP5. See [Troubleshooting](#troubleshooting).

## Status LEDs and button

The LEDs and the button sit on the bottom edge. They're optional parts, so your board may not have them.

| LED | Off | On | Blinking (about 2 Hz) |
|---|---|---|---|
| **Green** (D1, power) | 5 V output to the Pi is off | 5 V output to the Pi is on | — |
| **Amber** (D2, battery) | Low battery, countdown, or halted | Mains present, battery full | Mains present and charging, **or** running on battery |
| **Red** (D3, fault) | No warning | Pi halted after a low-battery shutdown, waiting for mains | Battery low (under about 20 %), or the 45 s shutdown countdown is running |

The amber blink looks the same when charging and when running on battery. To tell them apart, use the serial
`status` command, or check the battery state the Pi reports.

**Button (SW1):** presses the Pi's power button. Each press sends one 500 ms pulse on `PWR_BTN` (J3, wired to the
Pi 5's power-button pad): with the Pi off it boots, with the Pi running it asks it to shut down. Holding SW1 doesn't
repeat the pulse. Hold SW1 while powering up the board to get the USB DFU bootloader instead. A button wired from J7
BTN to GND does the same as SW1.

## Connecting the Pi

- **One cable, J2 to the Pi's USB-C power port.** It carries 5.14 V and the USB data link.
- **USB current limit:** until the USB PD source firmware is written, the Pi sees a plain 5 V supply and limits its
  own USB ports to 600 mA in total. The Pi itself still boots and runs normally.
- **Host mode:** the Pi's USB-C power port isn't a USB host by default, and the Pi must be the host to see the UPS.
  Add `dtoverlay=dwc2,dr_mode=host` to `config.txt` and reboot. Tested on a Pi 5 running Home Assistant OS.
  Other boards: see [COMPATIBILITY.md](COMPATIBILITY.md).
- **Power-button wake:** wire J3 to the Pi 5's power-button header. The UPS presses the Pi's power button when
  mains comes back after a low-battery shutdown.
- **Recommended:** set `POWER_OFF_ON_HALT=1` in the Pi's bootloader configuration (`sudo rpi-eeprom-config --edit`).
  A halted Pi 5 otherwise keeps drawing 1.5–2 W from the battery *(untested)*.

On Linux the UPS appears as a USB HID power device. NUT's `usbhid-ups` driver reads it with no extra software
(tested with the Home Assistant NUT add-on); `upower` should too *(untested)*. See [USB_HID_UPS_SPEC.md](USB_HID_UPS_SPEC.md).

## What happens during a power cut

1. **Mains fails.** The Pi keeps running from the battery with no interruption. Amber blinks; the Pi sees
   "discharging".
2. **Battery low (about 20 %).** Red blinks. The Pi sees a low-battery warning.
3. **Battery critical (about 5 %).** The UPS tells the Pi `ShutdownImminent` and starts a 45-second countdown. Linux
   should shut down cleanly. The countdown always runs to the end, even if mains comes back.
4. **Halted.** Red is solid. The 5 V output **stays on**, so a halted Pi keeps drawing power unless you set
   `POWER_OFF_ON_HALT=1`.
5. **Mains returns.** The UPS presses the Pi's power button (through J3) for about half a second, and the Pi boots.

Caveats:

- The percentage comes from counting current in and out, corrected by the battery voltage at rest. It's an
  estimate, so the 5 % trip point isn't at a fixed voltage.
- If the Pi hasn't fully halted when the button press comes, the press may start a shutdown instead of a boot.
- The board has no deep-sleep mode. With mains gone, the electronics keep drawing a little from the battery after the Pi
  is off. Don't leave a board on a flat battery for long: the cells' protection is the last line of defence.

## Serial console

The UPS also appears as a USB serial port on the Pi (or any computer on J2). Connect at 115200 baud:

```bash
screen /dev/ttyACM0 115200
```

On macOS the port is `/dev/cu.usbmodem*`.

| Command | Does |
|---|---|
| `help` | List the commands. |
| `status` | Voltages, battery %, charging state, temperature, flags and the power state. |
| `shutdown` | Start the shutdown sequence now (45 s countdown, then halted). |
| `powercut` | Turn off the 5 V output immediately, and keep it off until `poweron`. **This cuts the Pi's power with no warning.** |
| `poweron` | Turn the 5 V output back on. |
| `pulse-pwr` | Press the Pi's power button once (through J3). |
| `sim on` / `sim off`, `sim ac 0\|1`, `sim soc N` | Simulation mode for testing the Pi side without pulling plugs. |
| `reboot-bootloader` | Restart into ST's USB DFU bootloader for a firmware update. |

## Updating the firmware

Build it (needs `arm-none-eabi-gcc` with newlib):

```bash
cd firmware/stm32 && make deps && make
```

**Over USB (DFU):** a blank chip starts in ST's USB DFU bootloader by itself. On a chip that already has firmware,
send `reboot-bootloader` on the serial console. Then:

```bash
cd firmware/stm32 && make flash
```

**Over SWD:** connect a CMSIS-DAP probe or ST-Link to TP6–TP9 (GND, SWDIO, SWCLK, NRST). The board needs its own
power (a battery) while you do this.

```bash
openocd -f interface/cmsis-dap.cfg -f target/stm32g0x.cfg -c "adapter speed 1000" \
  -c "program firmware/stm32/build/fw.bin 0x08000000 verify reset exit"
```

> **Caveat: after the first flash of a blank chip, power-cycle the board.** The chip decides at power-up whether it
> boots the bootloader or your firmware, and on a blank chip it chose the bootloader. A reset isn't enough: it stays in
> the bootloader until power is removed, which with a battery fitted means disconnecting the battery too.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| No LEDs, nothing on J2, with J1 plugged in | No battery attached. The charger trips its short-circuit protection at power-up and switches itself off. Connect a battery, then replug J1. |
| No LEDs with a battery attached | Battery flat, its BMS has tripped, or it's in backwards. Measure BAT (TP3) against GND. A flat pack's BMS may need a charge to reset: connect J1. |
| It works only while a debug probe is connected | A probe that supplies 3.3 V to TP5 feeds the system rail (about 2.85 V) through the 3.3 V regulator. That hides the no-battery start-up problem above. Fit a battery. |
| SWD can't connect | The board isn't powered. SWD needs board power, from the battery or J1 with a battery attached. |
| Firmware doesn't run after flashing over SWD | First flash of a blank chip: power-cycle the board. |
| Pi boots but its USB devices brown out | The 600 mA USB limit applies until USB PD source support is written. Use a powered hub. |
| Pi doesn't see the UPS | Charge-only cable, or the Pi's USB-C port isn't in host mode. See [Connecting the Pi](#connecting-the-pi). |
| Pi doesn't come back on after a power cut | J3 isn't wired to the Pi's power-button header, or the Pi wasn't fully halted when the press came. |

## Specifications and limits

| | |
|---|---|
| Input (J1) | USB-C. 5 V today; 12 V requested once the PD sink firmware is written. |
| Output (J2) | 5.14 V, up to 5 A from the buck converter. USB PD 5 V / 5 A to the Pi is planned, not written. |
| Battery | 2S Li-ion (two 18650 cells or a 2S pack), 7.2–7.4 V nominal. |
| Charging | 8.2 V (4.1 V a cell), 1 A. Input current limited to 3 A. |
| Switch-over | None: the battery and the charger feed the same rail, so there's no gap. |
| Low battery warning / shutdown | About 20 % / 5 %, from the firmware's charge estimate. |
| Protection | Charger limits and a board-temperature sensor. No on-board BMS, no balancing, no reverse-polarity protection. |
| Board | 100 × 58 mm, 2-layer, M2.5 mounting holes, R3 corners. |

The circuit, pin map and open questions are in [hw-v2/DESIGN.md](../hw-v2/DESIGN.md).

## The v1 board (hw/)

The v1 board uses an RP2040 and a HUSB238 instead of the STM32. It has the same charger and power stage, so the battery
and power-up caveats above apply to it too. Differences:

- It always offers the Pi a Type-C 3 A supply (no USB PD).
- To flash it, hold BOOTSEL while plugging it into a computer, then copy `pi_cemaker_fw.uf2` to the `RPI-RP2` drive.
  After that, `reboot-bootloader` does the same without the button.

See [hw/DESIGN.md](../hw/DESIGN.md).

## More

- [Use cases](USE_CASES.md): UPS, Pi laptop or cyberdeck.
- [USB HID UPS specification](USB_HID_UPS_SPEC.md)
- [Firmware roadmap](FIRMWARE_ROADMAP.md)
- [Cost estimate](COST_ESTIMATE.md)
- [Source on GitHub](https://github.com/georgestephanis/pi-cemaker)
