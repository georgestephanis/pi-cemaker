// bq25798.h: BQ25798 charger setup and telemetry from its ADC. Shared by hw/ (RP2040) and hw-v2 (STM32).
#pragma once
#include <stdint.h>
#include <stdbool.h>
#include "telemetry.h"

// Register read/write on the board's charger I2C bus. Return false on NACK or timeout.
// STM32: board.c (I2C1, PB6/PB7). RP2040: bq25798.c (I2C0, GP0/GP1).
bool board_i2c_read(uint8_t addr, uint8_t reg, uint8_t *buf, unsigned n);
bool board_i2c_write(uint8_t addr, uint8_t reg, uint8_t val);

void bq25798_init(void);
void bq25798_poll(telemetry_data_t *t, uint32_t dt_ms);
