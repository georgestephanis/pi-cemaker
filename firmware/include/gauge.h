// gauge.h: 2S pack state of charge from the BQ25798 ADC (VBAT, IBAT) on the hw/ board.
// Coulomb counting, re-anchored to the open-circuit voltage once the pack has rested.
// ponytail: no temperature or ageing compensation, fixed capacity. Upgrade path: MAX17205 class gauge.
#pragma once
#include <stdint.h>

#define GAUGE_REST_MA   30          // |IBAT| below this counts as resting
#define GAUGE_REST_MS   (20u * 60u * 1000u)   // rest this long before the OCV is trusted

// Rested OCV per cell at 0, 10, ... 100 %. Generic NMC 18650 curve (verify against the chosen cell),
// rescaled so 100 % is 4.10 V, the charger's VREG: that holds about 93 % of what a 4.20 V charge would.
// 0 % is 3.30 V, which matches the firmware's shutdown point in hw/DESIGN.md.
static const uint16_t GAUGE_OCV_MV[11] = {3300, 3477, 3568, 3628, 3677, 3723, 3776, 3837, 3907, 3994, 4100};

typedef struct {
    int64_t q;          // charge left above 0 %, mA·ms (exact: no rounding per update)
    int64_t cap;        // full pack, mA·ms (2S: one cell's capacity, not two)
    uint32_t rest_ms;
} gauge_t;

// Pack voltage (mV, rested) -> permille, linear between table points.
static inline int32_t gauge_ocv_permille(int32_t pack_mv) {
    int32_t c = pack_mv / 2;
    if (c <= GAUGE_OCV_MV[0]) return 0;
    if (c >= GAUGE_OCV_MV[10]) return 1000;
    int i = 0;
    while (c >= GAUGE_OCV_MV[i + 1]) i++;
    return i * 100 + (c - GAUGE_OCV_MV[i]) * 100 / (GAUGE_OCV_MV[i + 1] - GAUGE_OCV_MV[i]);
}

static inline void gauge_init(gauge_t *g, int32_t cap_mah, int32_t pack_mv) {
    g->cap = (int64_t)cap_mah * 3600000;
    g->q = g->cap * gauge_ocv_permille(pack_mv) / 1000;
    g->rest_ms = 0;
}

// ibat_ma: BQ25798 IBAT, positive = charging. Call at any steady rate.
static inline void gauge_update(gauge_t *g, int32_t ibat_ma, int32_t pack_mv, uint32_t dt_ms) {
    g->q += (int64_t)ibat_ma * dt_ms;
    if (g->q < 0) g->q = 0;
    if (g->q > g->cap) g->q = g->cap;
    g->rest_ms = (ibat_ma > -GAUGE_REST_MA && ibat_ma < GAUGE_REST_MA) ? g->rest_ms + (dt_ms < GAUGE_REST_MS ? dt_ms : GAUGE_REST_MS) : 0;
    if (g->rest_ms > GAUGE_REST_MS) g->rest_ms = GAUGE_REST_MS;   // no wrap after weeks at rest
    if (g->rest_ms >= GAUGE_REST_MS)
        g->q = g->cap * gauge_ocv_permille(pack_mv) / 1000;
}

static inline uint8_t gauge_percent(const gauge_t *g) {
    return (uint8_t)((g->q * 100 + g->cap / 2) / g->cap);
}

// Seconds to 0 % at the present discharge current; UINT32_MAX while charging or idle.
static inline uint32_t gauge_runtime_s(const gauge_t *g, int32_t ibat_ma) {
    if (ibat_ma > -GAUGE_REST_MA) return UINT32_MAX;
    return (uint32_t)(g->q / -ibat_ma / 1000);          // mA·ms / mA = ms
}
