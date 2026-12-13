# Compatibility: which hosts work

The UPS is a **USB device**: a HID Power Device (usage pages `0x84`/`0x85`) plus a CDC serial port. On J2 it
also **sources** 5 V. So the host it powers has to run its USB controller as a **host on its own power-input port**,
while it is being powered through that port. No standard Type-C role pair does that (a sink is normally the device),
so the host must force its data role. J2 is the board's only USB data port, so a host that can't do that still
gets power but no battery reporting. See [Fallbacks](#fallbacks).

Entries marked *(verify)* come from forum reports or docs, not from a test on our hardware.

## Single-board computers

| Board | Data on its power port? | Setting | Status |
|---|---|---|---|
| **Raspberry Pi 5** | Yes (dwc2, USB 2.0) | `dtoverlay=dwc2,dr_mode=host` in `config.txt`, then a full power cycle | **Tested** on hw-v2 with Home Assistant OS + NUT |
| Raspberry Pi 500 | Probably, same as the Pi 5 | Same overlay | *(verify)* |
| Raspberry Pi 4 B | Yes (dwc2) | Same overlay | Community reports *(verify)*. Needs 5 V / 3 A. |
| Raspberry Pi 400 | Yes | Same overlay | *(verify)* |
| CM5 on a carrier with USB-C power | Yes on the CM5 IO board and CMRAT | Same overlay | Reported working on HAOS *(verify)* |
| CM4 IO board | No, USB-C is power only *(verify)* | — | Not supported on one cable |
| Pi Zero 2 W | No: PWR IN is power only; the other micro-USB is the OTG port | — | Not supported on one cable |
| Pi 3 B+ and older | No: micro-USB is power only | — | Not supported on one cable |
| Radxa Rock 5B | Data role is sink only (Radxa, Oct 2025) | — | Not supported |
| Orange Pi 5 Plus | No: power-in USB-C is power only, no PD | — | Not supported |
| Jetson Orin Nano dev kit | No, and it needs 9–20 V on a barrel | — | Not supported |
| Odroid N2+ / C4 / M1 | No, barrel input | — | Not supported |

**Pi 5 notes.** Until the PD source firmware is verified on hardware, the Pi sees a plain 5 V supply and limits its
own USB ports to 600 mA. Set `usb_max_current_enable=1` in `config.txt` to lift that. Set `POWER_OFF_ON_HALT=1`
in the EEPROM so a halted Pi stops drawing from the cells.

## Microcontrollers (ESP32)

Only chips with **USB OTG** can be a host: **ESP32-S2, ESP32-S3 and ESP32-P4**. The original ESP32, C3, C6 and
H2 can't. Host mode doesn't need the chip to drive VBUS, so the UPS feeding 5 V into the board's native USB-C
port works electrically.

| Board | Notes |
|---|---|
| Seeed XIAO ESP32S3 | Single native USB-C port; host mode with external VBUS reported working *(verify)* |
| Adafruit QT Py ESP32-S3 | Native USB on its only port *(verify host mode)* |
| Waveshare ESP32-S3-Zero | *(verify)* |
| Lolin S3 Mini | *(verify)* |
| ESP32-S3-DevKitC-1 | Use the port labelled **USB**, not **UART** |

Software: ESP-IDF's `usb_host` plus the `espressif/usb_host_hid` component. A UPS isn't a boot-protocol
device, so the client parses raw reports. ESPHome's `usb_host` exists (S2, S3, P4) but only offers `usb_uart`,
not HID. Two ways in from ESPHome:

- `usb_uart` on our CDC port and parse the CLI's `status` output. Least new code.
- The third-party `bullshit/esphome-components` `ups_hid` component (open build issues on recent ESPHome).

None of this is written or tested for Pi-cemaker yet.

## Phones and tablets

Android phones that support OTG (e.g. Samsung S24 Ultra) **do not work today**. Plugged into J2, the phone
sees a power source, becomes the sink, and so takes the device role; nobody is host. (A Mac on J2 does the same.)

To make it work:
1. The PD firmware on J2 would need to accept or request a **data-role swap** (DR_Swap), so the phone becomes
   host while still charging. Whether Samsung's PD stack does this here is *(verify)*.
2. Android shows no UI for a USB UPS. An app would read it through Android's USB host API, either the HID
   reports or the CDC `status` command. A generic serial terminal app is enough to test.

Don't force host mode with an OTG adapter: the phone would then drive VBUS too, against J2.

## Host operating systems

Once the host enumerates the UPS, these read a HID Power Device with no extra driver:

| OS | How |
|---|---|
| Linux / Raspberry Pi OS | NUT `usbhid-ups`; `upower` lists it as a UPS *(verify)* |
| Home Assistant OS | NUT add-on + NUT integration. **Tested.** |
| Proxmox, Debian, Ubuntu | `apt install nut`, driver `usbhid-ups` |
| TrueNAS | Built-in UPS service (NUT). Older NUT builds may not match a new VID/PID. |
| OpenWrt | `nut-server` + `nut-driver-usbhid-ups` |
| Synology DSM | USB UPS support *(verify)* |
| macOS | UPS tab in Energy settings. Only if the Mac can be host, which it can't on J2 (see above). |
| Windows | "HID UPS Battery" in the battery flyout. Same host-role caveat as macOS. |

## Fallbacks

For a board that can't host on its power port, J2 still powers it. You lose the USB link: no HID battery, no
NUT. Use J3 (power button) for wake, and read state from SW1/LEDs. A second data path (a USB-C or JST-SH
data header to a USB-A host port) is a candidate for a later revision.
