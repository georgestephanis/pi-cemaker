# hw-v2 (STM32G0B1) firmware. `make deps` once, then `make`. Needs arm-none-eabi-gcc with newlib.
LIB      ?= lib
TINYUSB  ?= $(LIB)/tinyusb
CMSIS_G0 ?= $(LIB)/cmsis_device_g0
CMSIS    ?= $(LIB)/CMSIS_5
BUILD    := build

CC := arm-none-eabi-gcc
CFLAGS := -mcpu=cortex-m0plus -mthumb -Os -g -Wall -ffunction-sections -fdata-sections \
	-DSTM32G0B1xx -DBOARD_STM32=1 -DPICO_ON_DEVICE=0 \
	-DCFG_TUSB_MCU=OPT_MCU_STM32G0 -DCFG_TUSB_RHPORT0_MODE=OPT_MODE_DEVICE \
	-I. -I../include -I$(TINYUSB)/src -I$(CMSIS_G0)/Include -I$(CMSIS)/CMSIS/Core/Include
LDFLAGS := -mcpu=cortex-m0plus -mthumb -Tstm32g0b1.ld -Wl,--gc-sections --specs=nano.specs --specs=nosys.specs \
	-Wl,-Map=$(BUILD)/fw.map

SRC := board.c bq25798.c \
	../src/main.c ../src/usb_descriptors.c ../src/telemetry.c ../src/power_mgr.c ../src/cli.c \
	$(CMSIS_G0)/Source/Templates/gcc/startup_stm32g0b1xx.s \
	$(TINYUSB)/src/tusb.c $(TINYUSB)/src/common/tusb_fifo.c \
	$(TINYUSB)/src/device/usbd.c $(TINYUSB)/src/device/usbd_control.c \
	$(TINYUSB)/src/class/cdc/cdc_device.c $(TINYUSB)/src/class/hid/hid_device.c \
	$(TINYUSB)/src/portable/st/stm32_fsdev/dcd_stm32_fsdev.c \
	$(TINYUSB)/src/portable/st/stm32_fsdev/fsdev_common.c

$(BUILD)/fw.bin: $(BUILD)/fw.elf
	arm-none-eabi-objcopy -O binary $< $@
	arm-none-eabi-size $<

$(BUILD)/fw.elf: $(SRC) $(wildcard *.h ../include/*.h)
	@mkdir -p $(BUILD)
	$(CC) $(CFLAGS) $(SRC) $(LDFLAGS) -o $@

# Pinned upstream sources. ponytail: shallow clones, no submodules.
deps:
	git clone -q --depth 1 --branch 0.21.0 https://github.com/hathach/tinyusb $(TINYUSB)
	git clone -q --depth 1 --branch v1.4.5 https://github.com/STMicroelectronics/cmsis_device_g0 $(CMSIS_G0)
	git clone -q --depth 1 --branch 5.9.0 --filter=blob:none --sparse https://github.com/ARM-software/CMSIS_5 $(CMSIS)
	git -C $(CMSIS) sparse-checkout set CMSIS/Core/Include

flash: $(BUILD)/fw.bin
	dfu-util -a 0 -s 0x08000000:leave -D $<

clean:
	rm -rf $(BUILD)

.PHONY: deps flash clean
