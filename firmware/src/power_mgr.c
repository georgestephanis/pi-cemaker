#include "power_mgr.h"
#include "telemetry.h"

#if defined(PICO_ON_DEVICE) && PICO_ON_DEVICE
#include "pico/stdlib.h"
#include "hardware/gpio.h"
#include "hardware/sync.h"
#endif

static power_state_t s_pwr_state = PWR_STATE_INIT;
static uint32_t s_countdown_timer_ms = 0;
static uint32_t s_pwr_btn_pulse_timer_ms = 0;
static uint32_t s_led_blink_timer_ms = 0;
static bool s_manual_cut = false;
static bool s_led_toggle = false;
static uint32_t s_user_btn_ms = 0;  // how long SW1 has been held
static bool s_sim_user_btn = false;
static bool s_sim_out = true;
static uint32_t s_wake_ms = 0;     // LEDs shown while idle after a press of SW1
static bool s_idle = false;

// SW1 is active low. Host builds read a simulated level instead.
static bool user_btn_down(void) {
#if defined(PICO_ON_DEVICE) && PICO_ON_DEVICE
    return !gpio_get(PIN_USER_BTN);
#elif defined(BOARD_STM32) && BOARD_STM32
    return !board_gpio_get(PIN_USER_BTN);
#else
    return s_sim_user_btn;
#endif
}

void power_mgr_sim_user_button(bool down) {
    s_sim_user_btn = down;
}

// hw-v2/v3 see the Pi on J2's CC pins. hw/ (RP2040) can't, so it never idles.
static bool output_attached(void) {
#if defined(BOARD_STM32) && BOARD_STM32
    return pd_out_attached();
#elif defined(PICO_ON_DEVICE) && PICO_ON_DEVICE
    return true;
#else
    return s_sim_out;
#endif
}

void power_mgr_sim_output(bool attached) {
    s_sim_out = attached;
}

bool power_mgr_idle(void) {
    return s_idle;
}

static void set_gpio_output(unsigned int pin, bool high) {
#if defined(PICO_ON_DEVICE) && PICO_ON_DEVICE
    gpio_put(pin, high ? 1 : 0);
#elif defined(BOARD_STM32) && BOARD_STM32
    board_gpio_put(pin, high);  // pins are set up in board_init()
#else
    (void)pin;
    (void)high;
#endif
}

void power_mgr_init(void) {
#if defined(PICO_ON_DEVICE) && PICO_ON_DEVICE
    // Initialize 5V Regulator Enable (Active HIGH)
    // gpio_init() leaves the output latch at 0, so set the latch high before turning the driver on.
    // Otherwise 5V_EN is driven low for a few cycles and the Pi can brown out on every MCU reset.
    // The RP2040 pad also resets with its pull-down on, so drop it: R11 alone holds EN high.
    gpio_init(PIN_5V_EN);
    gpio_disable_pulls(PIN_5V_EN);
    gpio_put(PIN_5V_EN, 1); // Enable 5.1V output to Raspberry Pi 5 by default
    gpio_set_dir(PIN_5V_EN, GPIO_OUT);

    // Pi 5 power button: GP14 high turns on Q1, which pulls PWR_BTN low
    gpio_init(PIN_PWR_BTN);
    gpio_set_dir(PIN_PWR_BTN, GPIO_OUT);
    gpio_put(PIN_PWR_BTN, 0); // Q1 off, PWR_BTN released

    // Status LEDs
    gpio_init(PIN_LED_PWR);
    gpio_set_dir(PIN_LED_PWR, GPIO_OUT);
    gpio_put(PIN_LED_PWR, 1);

    gpio_init(PIN_LED_BAT);
    gpio_set_dir(PIN_LED_BAT, GPIO_OUT);
    gpio_put(PIN_LED_BAT, 0);

    gpio_init(PIN_LED_FAULT);
    gpio_set_dir(PIN_LED_FAULT, GPIO_OUT);
    gpio_put(PIN_LED_FAULT, 0);

    // User push button
    gpio_init(PIN_USER_BTN);
    gpio_set_dir(PIN_USER_BTN, GPIO_IN);
    gpio_pull_up(PIN_USER_BTN);
#endif

    s_manual_cut = false;
    s_pwr_state = PWR_STATE_MAINS_CHARGING;
    s_countdown_timer_ms = 0;
}

static void rail_write(bool enable) {
    set_gpio_output(PIN_5V_EN, enable);
    set_gpio_output(PIN_LED_PWR, enable && !s_idle);
}

// Used by the state machine. Ignored while a manual cut is in force.
static void rail_set(bool enable) {
    if (s_manual_cut) return;
    rail_write(enable);
}

// Manual control (CLI). Cutting the rail holds it off against the state machine
// until the rail is manually re-enabled; enabling returns control to automatic.
void power_mgr_force_5v_enable(bool enable) {
    s_manual_cut = !enable;
    rail_write(enable);
}

bool power_mgr_manual_cut_active(void) {
    return s_manual_cut;
}

void power_mgr_pulse_pi_power_button(void) {
    s_pwr_btn_pulse_timer_ms = PWR_BTN_PULSE_MS;
    set_gpio_output(PIN_PWR_BTN, 1); // Q1 on, PWR_BTN pressed
}

bool power_mgr_pi_button_pressed(void) {
    return s_pwr_btn_pulse_timer_ms > 0;
}

void power_mgr_request_clean_shutdown(void) {
    if (s_pwr_state != PWR_STATE_SHUTDOWN_PENDING && s_pwr_state != PWR_STATE_HALTED) {
        s_pwr_state = PWR_STATE_SHUTDOWN_PENDING;
        s_countdown_timer_ms = SHUTDOWN_GRACE_PERIOD_MS;
    }
}

power_state_t power_mgr_get_state(void) {
    return s_pwr_state;
}

const char* power_mgr_get_state_str(power_state_t state) {
    switch (state) {
        case PWR_STATE_INIT:                return "INITIALIZING";
        case PWR_STATE_MAINS_CHARGING:      return "MAINS_CHARGING";
        case PWR_STATE_MAINS_FULL:          return "MAINS_FULL";
        case PWR_STATE_BATTERY_DISCHARGING: return "BATTERY_DISCHARGING";
        case PWR_STATE_BATTERY_LOW:         return "BATTERY_LOW";
        case PWR_STATE_SHUTDOWN_PENDING:    return "SHUTDOWN_COUNTDOWN";
        case PWR_STATE_HALTED:              return "HALTED_WAITING_FOR_MAINS";
        default:                            return "UNKNOWN";
    }
}

uint32_t power_mgr_get_countdown_remaining_ms(void) {
    return s_countdown_timer_ms;
}

void power_mgr_tick(uint32_t delta_ms) {
    const telemetry_data_t* t = telemetry_get();

    // 0. Idle: no input and nothing on the output, so the LEDs stay dark. Decided first, so no step lights
    // them for part of a tick (that showed as a dim power LED). ponytail: the 5 V buck and the charger's
    // ADC stay on; cut them if idle draw matters.
    s_wake_ms = s_wake_ms > delta_ms ? s_wake_ms - delta_ms : 0;
    s_idle = !t->ac_present && !output_attached() && !s_wake_ms;

    // 1. Handle Pi 5 Power Button pulse timeout
    if (s_pwr_btn_pulse_timer_ms > 0) {
        if (delta_ms >= s_pwr_btn_pulse_timer_ms) {
            s_pwr_btn_pulse_timer_ms = 0;
            set_gpio_output(PIN_PWR_BTN, 0); // Release button
        } else {
            s_pwr_btn_pulse_timer_ms -= delta_ms;
        }
    }

    // 1b. SW1 passes through to the Pi's power button: one pulse per press, once it has
    // been held 50 ms (debounce). Holding it doesn't repeat. ponytail: a short press only;
    // the Pi itself turns a hold of its own button into a hard off.
    if (user_btn_down()) {
        if (s_user_btn_ms < USER_BTN_DEBOUNCE_MS && s_user_btn_ms + delta_ms >= USER_BTN_DEBOUNCE_MS) {
            power_mgr_pulse_pi_power_button();
            s_wake_ms = IDLE_WAKE_MS; s_idle = false;
        }
        s_user_btn_ms = s_user_btn_ms + delta_ms < USER_BTN_DEBOUNCE_MS ? s_user_btn_ms + delta_ms : USER_BTN_DEBOUNCE_MS;
    } else {
        s_user_btn_ms = 0;
    }

    // 2. LED Animation timer
    s_led_blink_timer_ms += delta_ms;
    if (s_led_blink_timer_ms >= 250) {
        s_led_blink_timer_ms = 0;
        s_led_toggle = !s_led_toggle;
    }

    // 3. State Machine Transitions
    switch (s_pwr_state) {
        case PWR_STATE_INIT:
        case PWR_STATE_MAINS_CHARGING:
        case PWR_STATE_MAINS_FULL:
            rail_set(true);
            if (!t->ac_present) {
                // AC power lost: switchover to battery discharge
                s_pwr_state = t->low_battery_warn ? PWR_STATE_BATTERY_LOW : PWR_STATE_BATTERY_DISCHARGING;
            } else if (t->fully_charged) {
                s_pwr_state = PWR_STATE_MAINS_FULL;
            } else {
                s_pwr_state = PWR_STATE_MAINS_CHARGING;
            }
            break;

        case PWR_STATE_BATTERY_DISCHARGING:
        case PWR_STATE_BATTERY_LOW:
            rail_set(true);
            if (t->ac_present) {
                // Mains restored
                s_pwr_state = PWR_STATE_MAINS_CHARGING;
            } else if (t->shutdown_imminent) {
                // Critical low battery (<5%): Initiate 45-second shutdown countdown
                s_pwr_state = PWR_STATE_SHUTDOWN_PENDING;
                s_countdown_timer_ms = SHUTDOWN_GRACE_PERIOD_MS;
            } else if (t->low_battery_warn) {
                s_pwr_state = PWR_STATE_BATTERY_LOW;
            }
            break;

        case PWR_STATE_SHUTDOWN_PENDING:
            rail_set(true); // Keep the rail on while Linux halts
            // The OS has been told to shut down, so always let the countdown finish,
            // even if mains returns. The rail is NOT cut: the Pi 5 is woken by its
            // power button, which also avoids the halted-PMIC draw when the user sets
            // POWER_OFF_ON_HALT=1 (issue #13).
            if (delta_ms >= s_countdown_timer_ms) {
                s_countdown_timer_ms = 0;
                s_pwr_state = PWR_STATE_HALTED;
            } else {
                s_countdown_timer_ms -= delta_ms;
            }
            break;

        case PWR_STATE_HALTED:
            rail_set(true);
            if (t->ac_present) {
                // Mains is back: press the Pi's power button once to boot it.
                power_mgr_pulse_pi_power_button();
                s_pwr_state = PWR_STATE_MAINS_CHARGING;
            }
            break;
    }

    // 4. Update status LEDs according to state
    if (s_idle) {
        set_gpio_output(PIN_LED_PWR, 0);
        set_gpio_output(PIN_LED_BAT, 0);
        set_gpio_output(PIN_LED_FAULT, 0);
    } else {
        if (s_pwr_state == PWR_STATE_MAINS_CHARGING) {
            set_gpio_output(PIN_LED_BAT, s_led_toggle); // Slow blink
            set_gpio_output(PIN_LED_FAULT, 0);
        } else if (s_pwr_state == PWR_STATE_MAINS_FULL) {
            set_gpio_output(PIN_LED_BAT, 1); // Solid on
            set_gpio_output(PIN_LED_FAULT, 0);
        } else if (s_pwr_state == PWR_STATE_BATTERY_DISCHARGING) {
            set_gpio_output(PIN_LED_BAT, s_led_toggle);
            set_gpio_output(PIN_LED_FAULT, 0);
        } else if (s_pwr_state == PWR_STATE_BATTERY_LOW || s_pwr_state == PWR_STATE_SHUTDOWN_PENDING) {
            set_gpio_output(PIN_LED_FAULT, s_led_toggle); // Fast blink warning
        } else if (s_pwr_state == PWR_STATE_HALTED) {
            set_gpio_output(PIN_LED_FAULT, 1); // Solid: Pi halted, waiting for mains
        }
    }
}
