#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>

#include "usb_descriptors.h"
#include "telemetry.h"
#include "power_mgr.h"
#include "cli.h"

static int test_count = 0;
static int pass_count = 0;

#define TEST_ASSERT(cond, msg) do { \
    test_count++; \
    if (cond) { \
        pass_count++; \
        printf("  [PASS] %s\n", msg); \
    } else { \
        printf("  [FAIL] %s (Line %d)\n", msg, __LINE__); \
    } \
} while(0)

void test_descriptor_structure(void) {
    printf("\n=== Test 1: HID Report Descriptor & Struct Alignment ===\n");

    // Check size of packed report structs
    TEST_ASSERT(sizeof(hid_ups_status_report_t) == 12, "hid_ups_status_report_t is exactly 12 bytes packed");
    TEST_ASSERT(sizeof(hid_ups_config_report_t) == 5, "hid_ups_config_report_t is exactly 5 bytes packed");
    TEST_ASSERT(hid_report_descriptor_len > 0, "HID report descriptor is populated");
    TEST_ASSERT(hid_report_descriptor[0] == 0x05 && hid_report_descriptor[1] == 0x84,
                "Usage Page is 0x84 (Power Device)");
}

void test_telemetry_and_soc(void) {
    printf("\n=== Test 2: Telemetry & State of Charge (SoC) Calculation ===\n");

    telemetry_init();
    telemetry_sim_enable(true);

    // Test 100% capacity at 8.4V
    telemetry_sim_set_soc(100);
    telemetry_sample_tick();
    const telemetry_data_t* t = telemetry_get();
    TEST_ASSERT(t->soc_pct == 100, "SoC is 100%");
    TEST_ASSERT(t->v_bat_mv >= 8350, "Battery voltage at 100% is >= 8.35V");
    TEST_ASSERT(!t->low_battery_warn, "No low battery warning at 100%");
    TEST_ASSERT(!t->shutdown_imminent, "No shutdown imminent at 100%");

    // Test 20% warning threshold
    telemetry_sim_set_ac(false);
    telemetry_sim_set_soc(20);
    telemetry_sample_tick();
    t = telemetry_get();
    TEST_ASSERT(t->discharging, "Discharging flag set when AC is false");
    TEST_ASSERT(t->low_battery_warn, "low_battery_warn asserted at 20% SoC");
    TEST_ASSERT(!t->shutdown_imminent, "shutdown_imminent NOT yet asserted at 20% SoC");

    // Test 5% critical threshold
    telemetry_sim_set_soc(5);
    telemetry_sample_tick();
    t = telemetry_get();
    TEST_ASSERT(t->low_battery_warn, "low_battery_warn asserted at 5% SoC");
    TEST_ASSERT(t->shutdown_imminent, "shutdown_imminent asserted at <= 5% SoC");
}

void test_power_manager_state_machine(void) {
    printf("\n=== Test 3: Power Management State Machine (shutdown countdown, halt, wake by power button) ===\n");

    telemetry_init();
    power_mgr_init();
    telemetry_sim_enable(true);

    // Initial state: AC present
    telemetry_sim_set_ac(true);
    telemetry_sim_set_soc(80);
    telemetry_sample_tick();
    power_mgr_tick(100);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_MAINS_CHARGING,
                "State is MAINS_CHARGING when AC is present");

    // Simulate AC unplug
    telemetry_sim_set_ac(false);
    telemetry_sample_tick();
    power_mgr_tick(100);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_BATTERY_DISCHARGING,
                "State transitions to BATTERY_DISCHARGING on AC loss");

    // Battery drops to 15% (warning)
    telemetry_sim_set_soc(15);
    telemetry_sample_tick();
    power_mgr_tick(100);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_BATTERY_LOW,
                "State transitions to BATTERY_LOW at 15%");

    // Battery drops to critical 4% -> triggers shutdown countdown
    telemetry_sim_set_soc(4);
    telemetry_sample_tick();
    power_mgr_tick(100);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_SHUTDOWN_PENDING,
                "State transitions to SHUTDOWN_PENDING at <= 5%");
    hid_ups_status_report_t r;
    hid_build_ups_report(&r);
    TEST_ASSERT(r.report_id == REPORT_ID_UPS_STATUS && (r.present_status & UPS_STATUS_SHUTDOWN_IMMINENT)
                && (r.present_status & UPS_STATUS_DISCHARGING) && r.remaining_capacity == 4,
                "HID report flags ShutdownImminent, discharging and 4 %");
    TEST_ASSERT(r.percent_load == 40 && r.battery_voltage_mv == r.voltage_mv && r.input_voltage_mv == telemetry_get()->v_bus_in_mv,
                "HID report carries load (10.2 W of 25 W = 40 %) and both voltages");
    TEST_ASSERT(power_mgr_get_countdown_remaining_ms() > 40000,
                "Grace period starts at ~45 seconds");

    // Advance timer by 30 seconds: 5V rail should STILL BE ON while Linux halts
    power_mgr_tick(30000);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_SHUTDOWN_PENDING,
                "State remains SHUTDOWN_PENDING during 45s countdown (5V rail preserved)");

    // Advance past 45 seconds: Pi should be halted; rail stays ON (no cut)
    power_mgr_tick(16000);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_HALTED,
                "State transitions to HALTED after 45s");

    // Mains returns: Pi power button is pressed to boot it
    telemetry_sim_set_ac(true);
    telemetry_sample_tick();
    power_mgr_tick(100);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_MAINS_CHARGING,
                "State returns to MAINS_CHARGING when mains returns");
}

void test_manual_override(void) {
    printf("\n=== Test 4: Manual 5V cut is not overwritten by the state machine ===\n");

    telemetry_init();
    telemetry_sim_enable(true);
    telemetry_sim_set_ac(true);
    power_mgr_init();

    power_mgr_force_5v_enable(false);
    for (int i = 0; i < 10; i++) power_mgr_tick(10);
    TEST_ASSERT(power_mgr_manual_cut_active(), "Manual cut persists across state machine ticks");

    power_mgr_force_5v_enable(true);
    TEST_ASSERT(!power_mgr_manual_cut_active(), "Re-enabling returns control to the state machine");

    power_mgr_force_5v_enable(false);
    power_mgr_init();
    TEST_ASSERT(!power_mgr_manual_cut_active(), "power_mgr_init clears a manual cut");
}

void test_mains_returns_during_countdown(void) {
    printf("\n=== Test 5: Mains returning mid-countdown still power-cycles the Pi ===\n");

    telemetry_init();
    telemetry_sim_enable(true);
    telemetry_sim_set_ac(false);
    power_mgr_init();
    telemetry_sim_set_soc(4);
    telemetry_sample_tick();
    power_mgr_tick(100);
    power_mgr_tick(100);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_SHUTDOWN_PENDING, "Countdown started");

    telemetry_sim_set_ac(true);
    telemetry_sample_tick();
    power_mgr_tick(20000);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_SHUTDOWN_PENDING,
                "Countdown is not cancelled when mains returns");

    power_mgr_tick(26000);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_HALTED, "Countdown completes, then HALTED");
    power_mgr_tick(100);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_MAINS_CHARGING, "Power button pulse issued; back to normal");

    printf("\n=== Test 6: CLI shutdown with mains present cycles the rail ===\n");
    power_mgr_init();
    power_mgr_request_clean_shutdown();
    power_mgr_tick(100);
    TEST_ASSERT(power_mgr_get_state() == PWR_STATE_SHUTDOWN_PENDING, "Requested shutdown is not cancelled by mains");
}

void test_user_button(void) {
    printf("\n=== Test 7: SW1 presses the Pi's power button once per press ===\n");
    power_mgr_init();
    power_mgr_tick(PWR_BTN_PULSE_MS);  // let any earlier pulse finish
    power_mgr_sim_user_button(true);
    power_mgr_tick(10);
    TEST_ASSERT(!power_mgr_pi_button_pressed(), "A 10 ms blip is debounced");
    power_mgr_tick(40);
    TEST_ASSERT(power_mgr_pi_button_pressed(), "Held 50 ms: PWR_BTN pulse starts");
    power_mgr_tick(PWR_BTN_PULSE_MS);
    power_mgr_tick(1000);
    TEST_ASSERT(!power_mgr_pi_button_pressed(), "Holding SW1 doesn't repeat the pulse");
    power_mgr_sim_user_button(false);
    power_mgr_tick(10);
    power_mgr_sim_user_button(true);
    power_mgr_tick(50);
    TEST_ASSERT(power_mgr_pi_button_pressed(), "Release and press again: second pulse");
    power_mgr_sim_user_button(false);
}

void test_idle(void) {
    printf("\n=== Test 8: idle with no input and nothing on the output ===\n");
    power_mgr_init();
    telemetry_sim_enable(true);
    telemetry_sim_set_ac(false);
    power_mgr_tick(IDLE_WAKE_MS);  // let any earlier SW1 wake run out
    TEST_ASSERT(!power_mgr_idle(), "Pi on the output: not idle");
    power_mgr_sim_output(false);
    power_mgr_tick(10);
    TEST_ASSERT(power_mgr_idle(), "No input, no Pi: idle");
    power_mgr_sim_user_button(true);
    power_mgr_tick(50);
    power_mgr_sim_user_button(false);
    TEST_ASSERT(!power_mgr_idle(), "SW1 wakes the LEDs");
    power_mgr_tick(IDLE_WAKE_MS);
    TEST_ASSERT(power_mgr_idle(), "...for IDLE_WAKE_MS");
    telemetry_sim_set_ac(true);
    power_mgr_tick(10);
    TEST_ASSERT(!power_mgr_idle(), "Input back: not idle");
    power_mgr_sim_output(true);
    telemetry_sim_enable(false);
}

int main(void) {
    printf("====================================================\n");
    printf("  Running Pi-cemaker Firmware & HID Test Suite      \n");
    printf("====================================================\n");

    test_descriptor_structure();
    test_telemetry_and_soc();
    test_power_manager_state_machine();
    test_manual_override();
    test_mains_returns_during_countdown();
    test_user_button();
    test_idle();

    printf("\n----------------------------------------------------\n");
    printf("Test Results: %d / %d tests passed (%.1f%%)\n",
           pass_count, test_count, (float)pass_count * 100.0f / (float)test_count);
    printf("====================================================\n");

    return (pass_count == test_count) ? 0 : 1;
}
