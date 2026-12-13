// bq25798.c: BQ25798 at 0x6B. Register map from the TI datasheet (SLUSE22). (verify on hardware)
#include "bq25798.h"
#include "gauge.h"
#if defined(BOARD_STM32) && BOARD_STM32
#include "board.h"  // pd_ma
#endif

#define BQ 0x6B

#if defined(PICO_ON_DEVICE) && PICO_ON_DEVICE
#include "hardware/i2c.h"
#include "hardware/gpio.h"

// hw/: I2C0 on GP0 (SDA) / GP1 (SCL), 4.7k board pull-ups. 10 ms timeout per transfer, like the STM32 side.
bool board_i2c_read(uint8_t addr, uint8_t reg, uint8_t *buf, unsigned n) {
    return i2c_write_timeout_us(i2c0, addr, &reg, 1, true, 10000) == 1
        && i2c_read_timeout_us(i2c0, addr, buf, n, false, 10000) == (int)n;
}

bool board_i2c_write(uint8_t addr, uint8_t reg, uint8_t val) {
    uint8_t b[2] = {reg, val};
    return i2c_write_timeout_us(i2c0, addr, b, 2, false, 10000) == 2;
}
#endif

static uint16_t s_iindpm;  // mA last written
static gauge_t s_gauge;
static bool s_gauge_ok;

static int16_t be16(const uint8_t *p) { return (int16_t)(p[0] << 8 | p[1]); }

void bq25798_init(void) {
#if defined(PICO_ON_DEVICE) && PICO_ON_DEVICE
    static bool s_bus;
    if (!s_bus) {
        i2c_init(i2c0, 100000);
        gpio_set_function(0, GPIO_FUNC_I2C);
        gpio_set_function(1, GPIO_FUNC_I2C);
        s_bus = true;
    }
#endif
    uint8_t r;
    if (board_i2c_read(BQ, 0x10, &r, 1)) board_i2c_write(BQ, 0x10, r & ~0x07);  // WATCHDOG off: no register reset after 40 s
    if (board_i2c_read(BQ, 0x14, &r, 1)) board_i2c_write(BQ, 0x14, r | 0x20);   // EN_IBAT: sense discharge current too
    board_i2c_write(BQ, 0x2E, 0x80);                                             // ADC_EN, continuous, 15-bit
    // D+/D- float on the board, so input-source detection would guess the limit. Turn it off and set it ourselves.
    if (board_i2c_read(BQ, 0x11, &r, 1)) board_i2c_write(BQ, 0x11, r & ~0x40);  // AUTO_INDET_EN off
    // Charge setup for the 2S 3000 mAh pack. 16-bit registers, high byte first, 10 mV / 10 mA per bit.
    board_i2c_write(BQ, 0x01, 0x03); board_i2c_write(BQ, 0x02, 0x34);           // VREG  8200 mV: 4.10 V/cell, slower ageing
    board_i2c_write(BQ, 0x03, 0x00); board_i2c_write(BQ, 0x04, 0x64);           // ICHG  1000 mA: less heat near the cells
    board_i2c_write(BQ, 0x06, 0x01); board_i2c_write(BQ, 0x07, 0x2C);           // IINDPM 3000 mA
    s_iindpm = 3000;
    // ponytail: EN_EXTILIM stays on, so the ILIM_HIZ resistor still caps IINDPM above what PD asks for.
}

void bq25798_poll(telemetry_data_t *t, uint32_t dt_ms) {
    uint8_t st[5], adc[18], ctl;  // REG1B..1F status, REG31..42 IBUS IBAT VBUS VAC1 VAC2 VBAT VSYS TS TDIE
    if (!board_i2c_read(BQ, 0x2E, &ctl, 1)) return;
    if (!(ctl & 0x80)) { bq25798_init(); return; }  // charger missed init at boot, or reset itself
    if (!board_i2c_read(BQ, 0x1B, st, sizeof st) || !board_i2c_read(BQ, 0x31, adc, sizeof adc)) return;
    // hw-v3's cell NTC (TH2) is hand-fitted. Missing, TS sits at the bias divider (~85 % of REGN), which the
    // charger reads as below 0 °C and stops charging. A fitted 103AT reads under 81 % even at -20 °C, so above
    // 83 % (850 x 0.0977 %) means no NTC: set TS_IGNORE (REG18 bit 0). The watchdog is off, so it sticks.
    // ponytail: an NTC that breaks open later also looks unfitted and loses the cell-temperature cutoff.
#if defined(BOARD_STM32) && BOARD_STM32
    // IINDPM follows J1's PD contract (pd.c). Without one, 3 A as set in init.
    uint16_t ma = pd_ma ? (pd_ma > 3300 ? 3300 : pd_ma) : 3000;
    if (ma != s_iindpm && board_i2c_write(BQ, 0x06, ma / 10 >> 8) && board_i2c_write(BQ, 0x07, ma / 10 & 0xFF)) s_iindpm = ma;
#endif
    uint8_t ntc;
    bool no_ntc = be16(adc + 14) > 850;
    if (board_i2c_read(BQ, 0x18, &ntc, 1) && (ntc & 1) != no_ntc) board_i2c_write(BQ, 0x18, (ntc & ~1) | no_ntc);
    // A full 15-bit ADC pass takes ~250 ms and VBAT reads 0 until then. Seeding the gauge from that would latch 0 %.
    // ponytail: a 2S pack under 5 V (missing or dead) also lands here, so telemetry keeps its boot defaults.
    if (be16(adc + 10) < 5000) return;

    t->v_bus_in_mv    = be16(adc + 4);
    t->v_bat_mv       = be16(adc + 10);
    t->current_bat_ma = be16(adc + 2);
    t->temp_c         = be16(adc + 16) / 2;  // ponytail: BQ die temperature (0.5 °C/bit), not the cell. TS (REG3F) is a % of REGN.
    t->v_out_mv       = 0;                   // ponytail: neither board has a 5 V sense divider
    t->current_out_ma = 0;                   // ponytail: no 5 V shunt either (#73)
    // Load = what comes in minus what goes into the cell. It includes the buck's and charger's losses,
    // so it reads a little high. On battery IBUS is 0 and this is -IBAT x VBAT.
    int32_t load_mw = ((int32_t)be16(adc) * t->v_bus_in_mv - (int32_t)t->current_bat_ma * t->v_bat_mv) / 1000;
    t->load_mw = load_mw < 0 ? 0 : load_mw > 65535 ? 65535 : (uint16_t)load_mw;

    // Charging to 4.10 V/cell stores about 93 % of the rated capacity: that is 100 % here.
    if (!s_gauge_ok) { gauge_init(&s_gauge, BATTERY_DESIGN_CAP_MAH * 93 / 100, t->v_bat_mv); s_gauge_ok = true; }
    gauge_update(&s_gauge, t->current_bat_ma, t->v_bat_mv, dt_ms);
    if ((st[1] >> 5) == 7) s_gauge.q = s_gauge.cap;   // charge done: full, whatever the count drifted to
    t->soc_pct = gauge_percent(&s_gauge);
    // On AC, the runtime is what the cell would give at this load, as if mains went now.
    uint32_t rt = gauge_runtime_s(&s_gauge, st[0] & 0x08 ? -(int32_t)(t->load_mw * 1000 / t->v_bat_mv) : t->current_bat_ma);
    t->runtime_secs = rt > 65535 ? 65535 : (uint16_t)rt;

    uint8_t chg = st[1] >> 5;
    t->ac_present    = st[0] & 0x08;            // PG_STAT
    t->charging      = chg >= 1 && chg <= 6;
    t->fully_charged = chg == 7;
    t->discharging   = !t->ac_present;
    t->fault_overtemp = st[4] & 0x01;           // TS_HOT on the cell NTC. The die runs past 55 °C while charging.
}
