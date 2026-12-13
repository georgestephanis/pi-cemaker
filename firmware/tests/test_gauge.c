// Host test for include/gauge.h:  cc -O2 -Wall -Iinclude -o /tmp/test_gauge tests/test_gauge.c && /tmp/test_gauge
#include <assert.h>
#include <stdio.h>
#include "gauge.h"

int main(void) {
    assert(gauge_ocv_permille(6000) == 0);
    assert(gauge_ocv_permille(8200) == 1000);           // 4.10 V/cell is full
    assert(gauge_ocv_permille(2 * 3723) == 500);
    assert(gauge_ocv_permille(2 * 3700) == 450);          // halfway between 40 % and 50 %

    gauge_t g;
    gauge_init(&g, 3000, 2 * 4100);
    assert(gauge_percent(&g) == 100);

    for (int i = 0; i < 1800; i++) gauge_update(&g, -1500, 7600, 1000);   // 1.5 A for 30 min = 750 mAh
    assert(gauge_percent(&g) == 75);
    assert(gauge_runtime_s(&g, -1500) == 5400);           // 2250 mAh / 1.5 A = 1.5 h
    assert(gauge_runtime_s(&g, 500) == UINT32_MAX);

    gauge_update(&g, 0, 2 * 3723, GAUGE_REST_MS - 1);     // not rested long enough: no re-anchor
    assert(gauge_percent(&g) == 75);
    gauge_update(&g, 0, 2 * 3723, 1);                     // rested: snaps to the OCV (50 %)
    assert(gauge_percent(&g) == 50);

    for (int i = 0; i < 10000; i++) gauge_update(&g, -3000, 6400, 1000);
    assert(gauge_percent(&g) == 0);                       // clamps, no underflow
    puts("gauge ok");
    return 0;
}
