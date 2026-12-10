# 🫀 Pi-cemaker

**A minimalist, open-source 2× 18650 USB-C PD Uninterruptible Power Supply for Raspberry Pi 5**

> *"Keeps your Pi's heartbeat going when the mains flatline."*

> [!CAUTION]
> **UNDER ACTIVE CONSTRUCTION / PROTOTYPE PHASE**
> 
> This project is currently an active work-in-progress and is **not complete yet**. It is **certainly NOT for sale**, nor is it ready for production deployment. Schematics, firmware, and PCB designs are evolving rapidly and are shared strictly for open-source collaborative hardware and firmware development.

📖 **[User manual](https://georgestephanis.github.io/pi-cemaker/)**: setup, LEDs, caveats and troubleshooting.

---

## ⚡ Overview

**Pi-cemaker** is a streamlined, single-board DC Uninterruptible Power Supply (UPS) designed specifically for the Raspberry Pi 5 (and other 5V USB-C single-board computers). It sits inline between your USB-C PD power adapter and your Raspberry Pi, using **two standard 18650 Li-ion cells** (2S configuration) for seamless battery backup with **zero millisecond switchover delay**.

Unlike traditional complex DIY or commercial UPS designs that require multi-board stacks, proprietary microcontrollers, and custom host background daemons, **Pi-cemaker** is engineered for radical simplicity:

- **Single-Board Simplicity:** Everything (charger, 5 V buck and MCU) lives on one 100 × 58 mm 2-layer PCB.
- **Native USB HID UPS (Plug & Play):** Emulates standard USB HID Power Device Class (`0x84` / `0x85`). Linux (`upower`, `systemd-logind`, `NUT`) natively recognizes it as a system battery—giving you desktop battery status and automated clean shutdown out of the box with **zero software to install**.
- **Not just a UPS:** The same board powers a Pi laptop or cyberdeck, and the Pi reads battery and charging state over USB instead of GPIO and custom software. See [`docs/USE_CASES.md`](docs/USE_CASES.md).
- **Ubiquitous Cells:** Uses two standard, user-replaceable 18650 cells in onboard clips (or an external 2S pack).
- **5 V to the Pi 5:** 5.14 V from a TPS565208 buck. `hw/` advertises Type-C 3 A. `hw-v2/` has a USB PD source for the Pi 5's 5 V / 5 A mode (1.6 A downstream USB), but the PD source policy isn't written yet. The PD sink on J1 is (`firmware/stm32/pd.c`).
- **One MCU:** RP2040 (`hw/`) or STM32G0B1 (`hw-v2/`), running open-source C firmware built on TinyUSB.

---

## 📐 System Architecture at a Glance

The diagram is the original concept. The boards that exist are generated in [`hw/`](hw/DESIGN.md) (RP2040, HUSB238, BQ25798 charger, TPS565208 5 V buck, Type-C 3 A to the Pi) and [`hw-v2/`](hw-v2/DESIGN.md) (STM32G0B1 with USB PD source for 5 V / 5 A, PD sink written, source not yet), plus the hand-solderable [`hw-mod/`](hw-mod/DESIGN.md) kit.

```text
USB-C PD In (9–20V)                                             Raspberry Pi 5
       │                                                               ▲
       ▼                                                               │ Single USB-C Cable
┌──────────────┐     Power Path      ┌─────────────────┐               │ (5V/5A Power +
│ USB-PD Sink  │────────────────────▶│ 5V / 5A (25W)   │───────────────┤  Native USB HID UPS)
│   (HUSB238)  │                     │ Buck-Boost DC-DC│               │
└──────┬───────┘                     └────────┬────────┘               │
       │                                      ▲                        │
       ▼                                      │                        │
┌──────────────┐    Charge / Discharge        │                        │
│  2S Charger  │◀─────────────────────────────┘                        │
│  (MP2762A or │                                                       │
│   IP2368)    │◀───▶ [ 18650 Cell 1 ] + [ 18650 Cell 2 ] (2S, 7.4V)   │
└──────┬───────┘                                                       │
       │ I2C Telemetry                                                 │
       ▼                                                               │
┌─────────────────────────────────────────────────────────────┐        │
│                 Single MCU (RP2040 / RP2350)                │◀───────┘
│  - Reads V_bat, I_bat, V_in, V_out, Temp                    │
│  - Exposes USB HID Power Device (UPS) + CDC serial          │
└─────────────────────────────────────────────────────────────┘
```

---

## 📑 Project Documentation

Design documentation lives in [`docs/`](docs):

1. [**System Architecture (`docs/ARCHITECTURE.md`)**](docs/ARCHITECTURE.md) — Detailed block diagram, power path analysis, state machine, and power domain mapping.
2. [**Hardware Design & Schematics (`docs/HARDWARE_DESIGN.md`)**](docs/HARDWARE_DESIGN.md) — Component selection (Integrated vs Discrete), schematic design guidelines, battery clips, thermal considerations, and BOM.
3. [**USB HID UPS Specification (`docs/USB_HID_UPS_SPEC.md`)**](docs/USB_HID_UPS_SPEC.md) — USB HID Power Device (`0x84`) & Battery System (`0x85`) descriptor layout, Linux `upower`/`NUT` integration, and auto-shutdown sequences.
4. [**Firmware Roadmap (`docs/FIRMWARE_ROADMAP.md`)**](docs/FIRMWARE_ROADMAP.md) — Firmware architecture, TinyUSB stack setup, BQ25798 telemetry, coulomb-counting gauge, and test harness.
5. [**Critical Considerations & Edge Cases (`docs/CRITICAL_CONSIDERATIONS.md`)**](docs/CRITICAL_CONSIDERATIONS.md) — The "zombie halt" and power-button wake, RPi 5 `config.txt` requirements, reverse-polarity protection, 2S balancing, and dormant deep sleep.
6. [**Use Cases (`docs/USE_CASES.md`)**](docs/USE_CASES.md) — As a UPS, and as the power board for a Pi laptop or cyberdeck: battery and charging state over USB instead of GPIO.
7. [**Cost Estimate (`docs/COST_ESTIMATE.md`)**](docs/COST_ESTIMATE.md) — Rough fabrication, assembly and component costs for `hw/`, `hw-v2/` and both `hw-mod/` variants, at 5 and 100 boards.

---

## 🛠️ Tech Specs

| Parameter | Specification | Notes |
|---|---|---|
| **Input Power** | USB-C PD (9V, 12V, 15V, 20V) | Negotiated via HUSB238 or integrated PD PHY |
| **Output Power** | 5.14 V; 3 A on `hw/`, 5 A planned on `hw-v2/` | 5 A needs the hw-v2 PD source policy |
| **Battery Configuration** | 2S1P (2× 18650 Li-ion cells) | 7.2V–7.4V nominal, 8.4V max charge, 6.0V cutoff |
| **Switchover Time** | 0 ms (seamless) | Ideal diode / power-path topology |
| **Runtime** | ~1.5 to 3.5 hours | Based on typical Pi 5 loads (5–12W) with 3000mAh cells |
| **Microcontroller** | Raspberry Pi RP2040 (`hw/`) or STM32G0B1 (`hw-v2/`) | Native USB on both |
| **Host Protocol** | USB HID Power Device (Usage Page `0x84`) | Native kernel support on Linux / RPi OS / macOS |
| **Auxiliary Port** | Virtual USB-CDC Serial COM port | For raw telemetry, CLI diagnostics, & firmware updates |
| **Protection** | BQ25798 charge limits + board-temperature NTC; hw-v3 adds a 2S protector for the holders | v2 holders need protected 18650s; a J4 pack brings its own BMS (and any cell temperature cutoff) |

---

## 🚀 Getting Started with Development

To start developing in this repository:
- **Firmware Implementation:** See [`firmware/`](firmware) for the TinyUSB HID Power Device firmware, interactive CLI simulator, and test suite. Builds: host tests with `cmake` in `firmware/`, RP2040 with the Pico SDK, and STM32 (hw-v2) with `cd firmware/stm32 && make deps && make`.
- **Hardware & Schematics:** The current boards are generated by [`hw/build.py`](hw) (v1, RP2040) and [`hw-v2/build.py`](hw-v2) (v2, STM32G0B1), plus [`hw-mod/build.py`](hw-mod/DESIGN.md), a hand-solderable kit of a Pico and off-the-shelf modules in pro and budget variants; each folder has its KiCad files, gerbers, BOM and `DESIGN.md`. [`hardware/`](hardware) holds the earlier concept design.
- Review [`AGENTS.md`](AGENTS.md) for coding conventions, safety rules, and architecture guidelines.
- Explore [`docs/HARDWARE_DESIGN.md`](docs/HARDWARE_DESIGN.md) to evaluate the **Path A (Integrated IP2368)** vs. **Path B (Discrete MP2762A + Buck-Boost)** hardware choices.
- Explore [`docs/CRITICAL_CONSIDERATIONS.md`](docs/CRITICAL_CONSIDERATIONS.md) for vital edge cases around Pi 5 power-cycling, reverse cell insertion, and deep sleep.
- Explore [`docs/USB_HID_UPS_SPEC.md`](docs/USB_HID_UPS_SPEC.md) to inspect the TinyUSB HID Power Device implementation.

---

## 📄 License
- **Hardware:** [CERN-OHL-S v2](LICENSE) (strongly reciprocal: changed versions you distribute must be shared under the same licence)
- **Firmware:** [GPL-3.0-or-later](firmware/LICENSE). It builds on TinyUSB (MIT), pico-sdk (BSD-3-Clause) and ARM/ST CMSIS (Apache-2.0), which keep their own licences.
