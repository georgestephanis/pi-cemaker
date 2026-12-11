# 💻 Pi-cemaker Firmware

This directory contains the firmware for **Pi-cemaker** (RP2040 for `hw/`, STM32G0B1 in `stm32/` for `hw-v2/`), implementing native USB HID Power Device (`0x84` / `0x85`) and composite CDC ACM virtual serial telemetry.

> [!CAUTION]
> **UNDER ACTIVE CONSTRUCTION / PROTOTYPE PHASE**
> 
> This firmware is in active development and is **not complete yet**. It is **certainly NOT for sale** or production deployment.

---

## 🏗️ Architecture Overview

- **One loop on both MCUs:** TinyUSB (`tud_task`), the CDC command line and the HID Power Device reports (`ACPresent`, `Charging`, `Discharging`, `RemainingCapacity`, `RunTimeToEmpty`, `Voltage`, `PercentLoad`, input voltage, `ShutdownImminent`) run alongside a 10 ms control tick. The tick polls the BQ25798 over I2C at 10 Hz (`src/bq25798.c`, shared by both boards) and runs the power state machine: a 45-second shutdown countdown, then HALTED with the 5 V rail left on; when mains returns it pulses the Pi's `PWR_BTN`. A 1 s hardware watchdog resets a hung loop.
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
│   ├── telemetry.h             # telemetry struct and simulation hooks
│   ├── power_mgr.h             # State machine, GPIOs, and 45s shutdown countdown and wake-by-power-button
│   ├── gauge.h                 # Coulomb-counting fuel gauge
│   └── cli.h                   # CDC serial command-line interface
├── src/
│   ├── main.c                  # main loop, watchdog, TinyUSB callbacks
│   ├── bq25798.c               # BQ25798 charger driver (I2C), both boards
│   ├── usb_descriptors.c       # USB HID report descriptor and composite descriptors
│   ├── telemetry.c             # BQ25798 polling (host: OCV lookup), simulation engine
│   ├── power_mgr.c             # Power state transitions, 5V rail control, auto-reboot
│   └── cli.c                   # Serial terminal command parser
└── tests/
    ├── test_hid_and_power.c    # Unit tests for HID reports, SoC curves, & power manager
    ├── test_gauge.c            # Unit tests for gauge.h
    ├── sim_cli_runner.c        # Interactive desktop CLI simulator
    └── mock/tusb.h             # TinyUSB mock header for host builds
stm32/                          # hw-v2 port: Makefile, board.{c,h}, linker script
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
Same loop and BQ25798 driver as the RP2040; only `board.c` (clocks, GPIO, I2C1, USB, IWDG) differs.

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
