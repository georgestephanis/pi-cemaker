#ifndef TELEMETRY_H_
#define TELEMETRY_H_

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

// Battery limits for 2S Li-ion
#define BATTERY_MAX_MV          8200 // 4.10V per cell (charger VREG)
#define BATTERY_NOMINAL_MV      7400 // 3.70V per cell
#define BATTERY_WARN_MV         6800 // ~3.40V per cell (~20% SoC)
#define BATTERY_CRITICAL_MV     6200 // ~3.10V per cell (~5% SoC, initiates shutdown)
#define BATTERY_CUTOFF_MV       6000 // 3.00V per cell (hardware cut-off limit)
#define FULL_LOAD_MW            25000 // 5 V x 5 A: ups.load is a % of this
#define BATTERY_DESIGN_CAP_MAH  3000 // 2S1P of 3000 mAh cells: series cells share charge, so pack capacity is one cell's (about 22 Wh)

// Telemetry state structure
typedef struct {
    uint16_t v_bat_mv;          // Filtered battery voltage in mV
    uint16_t v_bus_in_mv;       // Filtered USB-C input voltage in mV
    uint16_t v_out_mv;          // Filtered 5.1V output voltage in mV
    int16_t  temp_c;            // Cell temperature in degrees C
    int16_t  current_bat_ma;    // Current into/out of battery (+ charging, - discharging)
    uint16_t current_out_ma;    // Current delivered to Pi 5 (mA)
    uint16_t load_mw;           // Estimated system load in mW (the Pi plus the buck's losses)
    uint8_t  soc_pct;           // State of charge (0 - 100%)
    uint16_t runtime_secs;      // Estimated seconds remaining until cutoff
    
    // Status flags
    bool ac_present;
    bool charging;
    bool discharging;
    bool fully_charged;
    bool low_battery_warn;
    bool shutdown_imminent;
    bool fault_overtemp;
    bool fault_undervoltage;

    // Simulation mode
    bool sim_mode_active;
} telemetry_data_t;

// API functions
void telemetry_init(void);
void telemetry_sample_tick(void); // Called periodically (e.g. 100 Hz or 10 Hz)
const telemetry_data_t* telemetry_get(void);

// Simulation controls (for testing host OS reaction without cutting physical wires)
void telemetry_sim_enable(bool enable);
void telemetry_sim_set_ac(bool ac_connected);
void telemetry_sim_set_soc(uint8_t soc_pct);
void telemetry_sim_step(uint32_t delta_ms);

#ifdef __cplusplus
}
#endif

#endif /* TELEMETRY_H_ */
