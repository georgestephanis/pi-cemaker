# Use cases

Pi-cemaker is a 2S battery, a charger and a 5 V supply that tell the Pi about themselves over USB. That makes it
a UPS, but it also makes it the power board for anything portable built around a Pi. Claims marked **(verify)**
haven't been tested on hardware yet.

## 1. UPS for a Pi on mains

This is the case the project started with. The board sits between a USB-C charger and the Pi. When mains drops, the
pack takes over with no gap. The Pi sees a USB HID Power Device and shuts down cleanly when the pack runs low. See
[`USB_HID_UPS_SPEC.md`](USB_HID_UPS_SPEC.md).

## 2. Power board for a Pi laptop or cyberdeck

In a laptop or cyberdeck the battery is the main supply and mains is the exception. The board does the same job the other way round:

- **Charging and running at once.** You can plug in a USB-C charger while the deck is running and unplug it again without a gap.
  The pack charges whenever input is present. You don't need a separate charger board, BMS board, boost converter or switch.
- **Battery state over USB, not GPIO.** The Pi reads percent, charging, AC present and time remaining from the
  same USB link. That works with Linux's own HID Power Device support (`upower`, NUT `usbhid-ups`), so you don't need:
  - an I2C fuel gauge wired to the GPIO header;
  - a device-tree overlay;
  - a Python daemon polling a register.
  
  The GPIO header stays free for the keyboard, display and other hardware in your build.
- **Clean shutdown on low battery.** Desktop power management treats it like any other battery source.
  `upower`'s critical action (`CriticalPowerAction` in `/etc/UPower/UPower.conf`) or NUT's
  `upsmon` shuts the Pi down before the pack cuts out. The SD card no longer gets corrupted when the battery runs out.
- **A power button that works when the Pi is off.** A FET drives the Pi's `PWR_BTN` pad through J3. The firmware maps the board's
  button SW1 (or a button on J7 BTN) to a press, so one front-panel button can start the Pi and request shutdown.
- **A serial console for free.** The same USB link also carries a CDC serial port with a CLI (`status`, raw telemetry,
  firmware update). It helps when the screen is off or the display driver is broken.

### Which board

| Board | Fit for a deck | Notes |
|---|---|---|
| [`hw/`](../hw/DESIGN.md) | Best fit | One USB-C cable from J2 to the Pi carries 5.1 V and the USB data. The board is 100 × 58 mm. On a Pi 5 that port is a device port: add `dtoverlay=dwc2,dr_mode=host` (see [`hw/DESIGN.md`](../hw/DESIGN.md#data-link-on-the-pi)), or run data from a USB-A port instead. Other hosts: [COMPATIBILITY.md](COMPATIBILITY.md). |
| [`hw-v2/`](../hw-v2/DESIGN.md) | Same, plus 5 A later | Adds a USB PD source so a Pi 5 can get its 5 V / 5 A mode. The PD policy isn't written yet. |
| [`hw-mod/`](../hw-mod/DESIGN.md) | Easiest to build | Hand-soldered modules. 5 V goes to the GPIO 5V pins on a screw terminal, and data goes from the Pico's micro-USB to a Pi USB-A port, so no overlay is needed. The board is larger (110 × 64 mm pro, 100 × 64 mm budget). The budget variant's INA226 firmware isn't written yet. |

### Things to plan for in a deck

- **Power budget.** A Pi 5 under load, a 7" display and charging at the same time can exceed a 12 V / 3 A (36 W) input.
  The boards handle this differently:
  - On `hw/` and `hw-v2/`, the BQ25798 cuts back charge current first, so the system gets priority.
  - On `hw-mod/`, the TP5100 doesn't, so use a 15 V contract or the 1 A charge setting. See [`hw-mod/DESIGN.md`](../hw-mod/DESIGN.md#limits-and-follow-ups).
- **Powering the display.** The 5 V output goes to the Pi only. If the display hangs off the Pi's USB, it shares the Pi's USB current limit.
  On a Pi 5 that is 600 mA, or 1.6 A once 5 A is negotiated or `usb_max_current_enable=1` is set. If that isn't enough, feed the display
  from its own 5 V tap. On `hw-mod/`, J6 can be wired to both the Pi and the display. The buck is rated 5 A, so check the total.
- **Runtime.** A rough guide: a 3000 mAh 2S pack holds about 22 Wh. A Pi 5 plus a display at 8–12 W runs for about 1.5–2.5 hours. The budget `hw-mod/`
  buck cuts out earlier: see [`hw-mod/DESIGN.md`](../hw-mod/DESIGN.md#variants).
- **Standby drain.** The MCU stays powered from the pack while the Pi is off, at about 30 mA on `hw-mod/`. That's fine
  for days. For weeks in a drawer, unplug the pack or add a switch on J4.
- **Heat.** In a closed case, keep the buck and the diodes away from the cells and give them some airflow.
- **Desktop battery icon (verify).** `upower` lists a HID Power Device as a UPS (`ups_hiddev0`), not as a laptop
  battery (`battery_BAT0`).
  - GNOME and KDE show UPS devices.
  - The Raspberry Pi OS taskbar battery plugin may only read `/sys/class/power_supply`, so it may not show it.
  - Shutdown on low battery works either way through `upower` or NUT. Check the icon on your desktop before relying on it.
