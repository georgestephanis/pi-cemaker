// pd.c: USB PD sink on UCPD1 (J1, CC1 = PA8, CC2 = PB15) for hw-v2 and hw-v3. Bare registers, no stack.
// Takes the highest fixed PDO up to PD_MAX_MV, then bq25798.c sets IINDPM from the contract. (verify on hardware)
// The UCPD doesn't send GoodCRC itself, so the receive interrupt sends it, and the Request right after it,
// well inside tSenderResponse.
// ponytail: no retries, no MessageID duplicate check, no Get_Sink_Cap / VDM / Not_Supported replies, no PPS.
// A source that insists on those resends Source_Capabilities or hard-resets back to 5 V. Add them if one does.
#include "stm32g0xx.h"
#include "board.h"

#define PD_MAX_MV 12000          // BQ25798 input is 24 V max. 12 V matches DESIGN.md.
#define SOP       0x8E318u       // K-codes Sync1 Sync1 Sync1 Sync2

volatile uint16_t pd_mv, pd_ma;  // live contract, 0 = none (5 V Type-C current)
static uint16_t s_req_mv, s_req_ma;
static uint8_t s_rx[30], s_n, s_id, s_rev = 1;  // header + 7 PDOs; spec rev echoed from the source

// Spin on a UCPD flag. Bounded, so a wedged PHY costs ~10 ms, not the watchdog.
static bool wait(uint32_t f) {
    for (uint32_t i = 0; i < 200000; i++) if (UCPD1->SR & f) return true;
    return false;
}

static void send(unsigned type, unsigned id, unsigned ndo, uint32_t obj) {
    uint16_t h = type | s_rev << 6 | id << 9 | ndo << 12;  // data role UFP, power role sink
    uint8_t b[6] = {h, h >> 8, obj, obj >> 8, obj >> 16, obj >> 24};
    UCPD1->TX_ORDSET = SOP;
    UCPD1->TX_PAYSZ = 2 + 4 * ndo;
    UCPD1->CR |= UCPD_CR_TXSEND;
    for (unsigned i = 0; i < 2 + 4 * ndo; i++) {
        if (!wait(UCPD_SR_TXIS | UCPD_SR_TXMSGDISC | UCPD_SR_TXMSGABT) || !(UCPD1->SR & UCPD_SR_TXIS)) break;
        UCPD1->TXDR = b[i];
    }
    wait(UCPD_SR_TXMSGSENT | UCPD_SR_TXMSGDISC | UCPD_SR_TXMSGABT);
    UCPD1->ICR = UCPD_ICR_TXMSGSENTCF | UCPD_ICR_TXMSGDISCCF | UCPD_ICR_TXMSGABTCF | UCPD_ICR_TXUNDCF;
}

static void request(unsigned ndo) {
    unsigned pos = 0, mv = 0, ma = 0;
    for (unsigned i = 0; i < ndo; i++) {
        const uint8_t *p = s_rx + 2 + 4 * i;
        uint32_t pdo = p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24;
        unsigned v = (pdo >> 10 & 0x3FF) * 50;
        if (pdo >> 30 == 0 && v <= PD_MAX_MV && v >= mv) { pos = i + 1; mv = v; ma = (pdo & 0x3FF) * 10; }
    }
    if (!pos) return;  // PDO 1 is always fixed 5 V, so only a malformed message lands here
    s_req_mv = mv; s_req_ma = ma;
    // Object position, USB comms capable, no USB suspend, operating = max current = the PDO's.
    send(2, s_id, 1, (uint32_t)pos << 28 | 1u << 25 | 1u << 24 | (ma / 10) << 10 | ma / 10);
    s_id = (s_id + 1) & 7;
}

static void receive(void) {
    unsigned h = s_rx[0] | s_rx[1] << 8, type = h & 0x1F, id = h >> 9 & 7, ndo = h >> 12 & 7;
    if (!ndo && type == 1) return;                   // GoodCRC for something we sent
    s_rev = h >> 6 & 3;
    send(1, id, 0, 0);                               // GoodCRC
    if (h & 0x8000) return;                          // extended message: ignored
    if (ndo && type == 1 && s_n >= 2 + 4 * ndo) request(ndo);       // Source_Capabilities
    else if (!ndo && type == 6) { pd_mv = s_req_mv; pd_ma = s_req_ma; }  // PS_RDY: contract live
    else if (!ndo && type == 13) { s_id = 0; send(3, s_id, 0, 0); s_id = 1; }  // Soft_Reset: Accept, caps follow
}

// Called from USB_UCPD1_2_IRQHandler, ahead of TinyUSB: a byte arrives every ~28 us.
void pd_irq(void) {
    uint32_t sr = UCPD1->SR & UCPD1->IMR;
    if (sr & UCPD_SR_RXORDDET) { s_n = 0; UCPD1->ICR = UCPD_ICR_RXORDDETCF; }
    if (sr & UCPD_SR_RXNE) { uint8_t c = UCPD1->RXDR; if (s_n < sizeof s_rx) s_rx[s_n++] = c; }
    if (sr & UCPD_SR_RXHRSTDET) { UCPD1->ICR = UCPD_ICR_RXHRSTDETCF; pd_mv = pd_ma = 0; s_id = 0; }
    if (sr & UCPD_SR_RXMSGEND) {
        bool ok = !(UCPD1->SR & UCPD_SR_RXERR) && s_n >= 2;
        UCPD1->ICR = UCPD_ICR_RXMSGENDCF | UCPD_ICR_RXOVRCF;
        if (ok) receive();
    }
}

void pd_init(void) {
    RCC->APBENR1 |= RCC_APBENR1_UCPD1EN;
    (void)RCC->APBENR1;
    // HSI16 / 2 = 8 MHz; half-bit /14 = 286 kbit/s; ST's reference values for the rest. SOP only.
    UCPD1->CFG1 = UCPD_CFG1_PSC_UCPDCLK_0 | 13u << UCPD_CFG1_HBITCLKDIV_Pos | 16u << UCPD_CFG1_IFRGAP_Pos
                | 7u << UCPD_CFG1_TRANSWIN_Pos | UCPD_CFG1_RXORDSETEN_0;
    UCPD1->CFG1 |= UCPD_CFG1_UCPDEN;
    UCPD1->CR = UCPD_CR_ANAMODE | UCPD_CR_CCENABLE;   // Rd on both CC pins first...
    SYSCFG->CFGR1 |= SYSCFG_CFGR1_UCPD1_STROBE;        // ...then drop the dead-battery Rd, so VBUS stays up
    UCPD1->IMR = UCPD_IMR_RXNEIE | UCPD_IMR_RXORDDETIE | UCPD_IMR_RXMSGENDIE | UCPD_IMR_RXHRSTDETIE;
}

// Main loop: aim the PHY at whichever CC sees the source's Rp. Detached (Rp gone) drops the contract.
void pd_poll(void) {
    uint32_t sr = UCPD1->SR;
    unsigned cc1 = sr >> UCPD_SR_TYPEC_VSTATE_CC1_Pos & 3, cc2 = sr >> UCPD_SR_TYPEC_VSTATE_CC2_Pos & 3;
    if (!cc1 && !cc2) { UCPD1->CR &= ~UCPD_CR_PHYRXEN; pd_mv = pd_ma = 0; s_id = 0; return; }
    if (!(UCPD1->CR & UCPD_CR_PHYRXEN))
        UCPD1->CR = (UCPD1->CR & ~UCPD_CR_PHYCCSEL) | (cc2 > cc1 ? UCPD_CR_PHYCCSEL : 0) | UCPD_CR_PHYRXEN;
}
