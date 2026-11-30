// board.h: hw-v2 (STM32G0B1CBT6) support used by the shared firmware sources.
#pragma once
#include <stdint.h>
#include <stdbool.h>

// Pins are encoded port * 16 + n: PA = 0, PB = 1.
#define BOARD_PIN(port, n) ((port) * 16 + (n))

void board_init(void);
uint32_t board_millis(void);
void board_gpio_put(unsigned pin, bool high);
bool board_gpio_get(unsigned pin);
// Register read/write on I2C1 (PB6/PB7). Return false on NACK or timeout.
bool board_i2c_read(uint8_t addr, uint8_t reg, uint8_t *buf, unsigned n);
bool board_i2c_write(uint8_t addr, uint8_t reg, uint8_t val);
void board_enter_dfu(void);

// bq25798.c: charger setup and telemetry from its ADC.
#include "telemetry.h"
void bq25798_init(void);
void bq25798_poll(telemetry_data_t *t, uint32_t dt_ms);
