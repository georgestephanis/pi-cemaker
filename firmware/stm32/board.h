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
void board_enter_dfu(void);
void board_watchdog_start(void);
void board_watchdog_kick(void);

#include "bq25798.h"  // board_i2c_read/write live in board.c
