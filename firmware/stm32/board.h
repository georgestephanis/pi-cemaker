// board.h: hw-v2/hw-v3 (STM32G0B1CBT6) support used by the shared firmware sources.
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
void board_sleep(void);  // until the next interrupt: SysTick wakes it every 1 ms, UCPD and USB sooner

// pd.c: USB PD sink on J1 (pd_mv/pd_ma) and source on J2 (pd_out_ma at 5 V). 0 = no contract.
extern volatile uint16_t pd_mv, pd_ma, pd_out_ma;
void pd_init(void);
void pd_poll(void);
void pd_irq(void);
bool pd_out_attached(void);

#include "bq25798.h"  // board_i2c_read/write live in board.c
