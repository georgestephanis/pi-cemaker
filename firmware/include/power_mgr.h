#ifndef POWER_MGR_H_
#define POWER_MGR_H_

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

// Hardware GPIO pin definitions
#if defined(BOARD_STM32) && BOARD_STM32
#include "board.h"
#define PIN_5V_EN               BOARD_PIN(1, 12) // PB12, 10k pull-up holds the rail on through reset
#define PIN_PWR_BTN             BOARD_PIN(1, 11) // PB11 -> Q1 -> Pi PWR_BTN (HIGH = press)
#define PIN_LED_PWR             BOARD_PIN(1, 0)  // PB0 green
#define PIN_LED_BAT             BOARD_PIN(1, 1)  // PB1 amber
#define PIN_LED_FAULT           BOARD_PIN(1, 2)  // PB2 red
#define PIN_USER_BTN            BOARD_PIN(1, 10) // PB10 SW1 to GND, internal pull-up
#else
#define PIN_5V_EN               15 // Controls TPS565208 5V buck enable (HIGH = ON, LOW = CUT)
#define PIN_PWR_BTN             14 // Open-drain gate to Raspberry Pi 5 PWR_BTN header
#define PIN_LED_PWR             16 // Green: Power indicator
#define PIN_LED_BAT             17 // Amber/Blue: Battery charging / discharging indicator
#define PIN_LED_FAULT           18 // Red: Fault / Over-temp / Low battery warning
#define PIN_USER_BTN            19 // Momentary push button (active LOW with pull-up)
#endif

// Power manager timing constants
#define SHUTDOWN_GRACE_PERIOD_MS 45000 // time allowed for Linux to halt after ShutdownImminent
#define PWR_BTN_PULSE_MS         500   // 500 ms button press pulse for Pi 5 power button
#define USER_BTN_DEBOUNCE_MS     50    // SW1 must be held this long to count as a press
#define IDLE_WAKE_MS             10000 // a press of SW1 shows the LEDs this long while idle

// Power state machine states
typedef enum {
    PWR_STATE_INIT = 0,
    PWR_STATE_MAINS_CHARGING,       // Mains AC present, battery charging, 5V rail ON
    PWR_STATE_MAINS_FULL,           // Mains AC present, battery full, float, 5V rail ON
    PWR_STATE_BATTERY_DISCHARGING,  // Mains AC absent, running on 2S battery, 5V rail ON
    PWR_STATE_BATTERY_LOW,          // Mains absent, battery < 20%, 5V rail ON, warning flag set
    PWR_STATE_SHUTDOWN_PENDING,     // Battery < 5%, ShutdownImminent asserted, 45s countdown active
    PWR_STATE_HALTED                // Countdown done; Pi halted, rail on, waiting for mains to press its power button
} power_state_t;

// API functions
void power_mgr_init(void);
void power_mgr_tick(uint32_t delta_ms);
power_state_t power_mgr_get_state(void);
const char* power_mgr_get_state_str(power_state_t state);
uint32_t power_mgr_get_countdown_remaining_ms(void);

// Manual control overrides
void power_mgr_force_5v_enable(bool enable); // false = hold rail off until re-enabled
bool power_mgr_manual_cut_active(void);
void power_mgr_pulse_pi_power_button(void);
void power_mgr_request_clean_shutdown(void);
bool power_mgr_pi_button_pressed(void);      // a PWR_BTN pulse is in progress
void power_mgr_sim_user_button(bool down);   // host tests: SW1 level
bool power_mgr_idle(void);                   // no input, nothing on the output: LEDs off, MCU may sleep
void power_mgr_sim_output(bool attached);    // host tests: a sink on the output

#ifdef __cplusplus
}
#endif

#endif /* POWER_MGR_H_ */
