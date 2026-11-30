# 💻 Pi-cemaker Firmware

This directory contains the firmware for **Pi-cemaker** (dual-core RP2040 for `hw/`, single-core STM32G0B1 in `stm32/` for `hw-v2/`), implementing native USB HID Power Device (`0x84` / `0x85`) and composite CDC ACM virtual serial telemetry.

> [!CAUTION]
> **UNDER ACTIVE CONSTRUCTION / PROTOTYPE PHASE**
> 
> This firmware is in active development and is **not complete yet**. It is **certainly NOT for sale** or production deployment.

---

## 🏗️ Architecture Overview

- **Dual-Core Task Separation (RP2040; the STM32 runs both in one loop):**
  - **Core 0 (USB & Host Interface):** Runs the TinyUSB device stack (`tud_task`), emits standard USB HID Power Device reports (`ACPresent`, `Charging`, `Discharging`, `RemainingCapacity`, `RunTimeToEmpty`, `Voltage`, `ShutdownImminent`), and handles the CDC interactive command-line interface.
  - **Core 1 (Sensors & Power State Machine):** Runs high-rate ADC sampling (100 Hz) with Exponential Moving Average (EMA) filtering for `V_BAT`, `V_BUS_IN` and `V_OUT` (temperature is not read on RP2040). Runs the power state machine: a 45-second shutdown countdown, then HALTED with the 5 V rail left on; when mains returns it pulses the Pi's `PWR_BTN`.
- **Standards target:** USB-IF HID Power Device Class v1.0. Host recognition (`upower`, `NUT`, macOS, Windows) has not been tested, and the usage IDs need checking (#5).

---

## 📂 Source Structure

```text
firmware/
├── CMakeLists.txt              # Builds RP2040 UF2 target and host test targets
├── pico_sdk_import.cmake       # Standard Pico SDK discovery
├── include/
│   ├── tusb_config.h           # TinyUSB configuration (HID + CDC)
│   ├── usb_descriptors.h       # HID Power Device report structures & endpoint defs
│   ├── telemetry.h             # ADC definitions, SoC calculations, and simulation hooks
│   ├── power_mgr.h             # State machine, GPIOs, and 45s shutdown countdown and wake-by-power-button
│   ├── gauge.h                 # Coulomb-counting fuel gauge (STM32)
│   └── cli.h                   # CDC serial command-line interface
├── src/
│   ├── main.c                  # Core 0 & Core 1 scheduling, TinyUSB callbacks
│   ├── usb_descriptors.c       # USB HID report descriptor and composite descriptors
│   ├── telemetry.c             # ADC filtering, 2S Li-ion OCV lookup, simulation engine
│   ├── power_mgr.c             # Power state transitions, 5V rail control, auto-reboot
│   └── cli.c                   # Serial terminal command parser
└── tests/
    ├── test_hid_and_power.c    # Unit tests for HID reports, SoC curves, & power manager
    ├── test_gauge.c            # Unit tests for gauge.h
    ├── sim_cli_runner.c        # Interactive desktop CLI simulator
    └── mock/tusb.h             # TinyUSB mock header for host builds
stm32/                          # hw-v2 port: Makefile, board.{c,h}, bq25798.c, linker script
```

---

## 🛠️ Building & Running

### 1. Host Tests & Simulation (macOS / Linux, No Hardware Required)

You can build and run the test suite and CLI simulator on your desktop using standard `cmake` and `clang`/`gcc`:

```bash
cd firmware
cmake -B build -S .
cmake --build build

# Run unit tests (verifies HID descriptors, SoC table, and the shutdown/wake state machine)
./build/pi_cemaker_test
./build/test_gauge

# Run interactive CLI simulator
./build/pi_cemaker_cli
```

### 2. RP2040 Target Build (Pico SDK)

To generate the `.uf2` firmware file for flashing to the RP2040 board:

```bash
export PICO_SDK_PATH=/path/to/pico-sdk
cd firmware
cmake -B build -S .
cmake --build build
```

This generates `firmware/build/pi_cemaker_fw.uf2`.

### 3. Flashing to RP2040
1. Hold the **BOOTSEL** button on Pi-cemaker while plugging into your computer via USB-C.
2. Drag and drop `pi_cemaker_fw.uf2` onto the `RPI-RP2` mass storage drive.
3. The RP2040 will reboot immediately and enumerate as both a UPS Power Device and a Virtual COM port.
4. Future updates can be initiated without pressing buttons by sending the `reboot-bootloader` command over serial.

### 4. hw-v2 (STM32G0B1) build

```bash
cd firmware/stm32
make deps   # pinned TinyUSB, CMSIS device and core headers into lib/
make        # build/fw.bin; needs arm-none-eabi-gcc with newlib
```

An empty chip boots ST's USB DFU ROM. Flash with `make flash` (dfu-util). After that, `reboot-bootloader` jumps back to the ROM.
Single core: the 10 ms control tick runs in the USB loop, and the charger's own ADC replaces the RP2040 dividers.

---

## ⌨️ Serial CLI Commands

Connect using any serial terminal (e.g. `screen /dev/cu.usbmodem* 115200` or `minicom`):

| Command | Description |
|---|---|
| `help` | List commands |
| `status` | Print real-time voltages, SoC%, charging state, temperature, and flags |
| `sim on` / `sim off` | Toggle software simulation mode |
| `sim ac <0\|1>` | Simulate AC wall power disconnect (`0`) or reconnect (`1`) |
| `sim soc <0-100>` | Force a specific battery State of Charge percentage |
| `shutdown` | Start the shutdown sequence: ShutdownImminent, then HALTED after 45 s. The rail stays on; mains return pulses `PWR_BTN` |
| `powercut` | Immediately drop the 5 V rail and hold it off until `poweron` |
| `poweron` | Re-enable 5.1V output rail |
| `pulse-pwr` | Pulse open-drain gate to Raspberry Pi 5 `PWR_BTN` header |
| `reboot-bootloader` | Jump into the ROM bootloader (RP2040 UF2, STM32 USB DFU) for flashing |
