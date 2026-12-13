// pd.c: USB PD for hw-v2 and hw-v3. Bare registers, no stack. (verify on hardware)
//  - Sink on UCPD1 (J1, CC1 = PA8, CC2 = PB15): takes the highest fixed PDO up to PD_MAX_MV, then bq25798.c
//    sets IINDPM from the contract.
//  - Source on UCPD2 (J2 to the Pi, CC1 = PD0, CC2 = PD2): Rp at 3 A, then one 5 V PDO. It's 5 A only when the
//    cable's e-marker says 5 A, which takes VCONN (Q2/Q3) on the other CC and a Discover Identity on SOP'.
//    J2 VBUS isn't switched here: 5V_EN stays high, so a crashed MCU never drops the Pi.
// The UCPD doesn't send GoodCRC itself, so the interrupt sends it, and any reply right after it, well inside
// tSenderResponse. Every transmit happens in the interrupt, so the two ports never send over each other.
// ponytail: no retries, no MessageID duplicate check, no Not_Supported / VDM replies, no PPS, and the source
// doesn't cycle VBUS on a hard reset. A partner that insists on those hard-resets or falls back to 5 V / 3 A.
#include "stm32g0xx.h"
#include "board.h"

#define PD_MAX_MV 12000          // BQ25798 input is 24 V max. 12 V matches DESIGN.md.
#define SOP       0x8E318u       // K-codes Sync1 Sync1 Sync1 Sync2
#define SOP1      0x31B18u       // SOP': Sync1 Sync1 Sync3 Sync3, to the cable's e-marker
#define PIN_VCONN(cc) ((cc) == 1 ? BOARD_PIN(0, 15) : BOARD_PIN(1, 3))  // PA15 -> Q2 -> CC1, PB3 -> Q3 -> CC2, low = on
#define HDR(type, ndo, id, rev, role) ((type) | (role) | (rev) << 6 | (id) << 9 | (ndo) << 12)
#define SRC (1u << 8)            // header power role: source. Data role is UFP on both ports (bit 5 clear).

struct port { UCPD_TypeDef *u; uint8_t rx[30], n; };  // header + 7 objects
static struct port p1 = {UCPD1}, p2 = {UCPD2};

volatile uint16_t pd_mv, pd_ma;  // J1 sink contract, 0 = none (5 V Type-C current)
volatile uint16_t pd_out_ma;     // J2 source contract at 5 V, 0 = none (Rp 3 A only)
static uint16_t s_req_mv, s_req_ma;
static uint8_t s_id, s_rev = 1;  // sink: MessageID, spec rev echoed from the source

// J2 source state. The main loop moves it along; the interrupt does the sending.
enum { DETACHED, CABLE, CAPS, CONTRACT };
static volatile uint8_t j2_state, j2_cc, j2_cable_ma, j2_kick;  // j2_kick: 1 = Discover Identity, 2 = caps
static volatile uint8_t j2_id, j2_cid, j2_caps_n;
static uint8_t j2_try;
static uint32_t j2_t, j2_open_t;

// Spin on a UCPD flag. Bounded, so a wedged PHY costs ~10 ms, not the watchdog.
static bool wait(UCPD_TypeDef *u, uint32_t f) {
    for (uint32_t i = 0; i < 200000; i++) if (u->SR & f) return true;
    return false;
}

static void send(UCPD_TypeDef *u, uint32_t ordset, uint16_t h, const uint32_t *obj) {
    unsigned len = 2 + 4 * (h >> 12 & 7);
    uint8_t b[30] = {h, h >> 8};
    for (unsigned i = 2; i < len; i++) b[i] = obj[(i - 2) / 4] >> 8 * ((i - 2) % 4);
    u->TX_ORDSET = ordset;
    u->TX_PAYSZ = len;
    u->CR |= UCPD_CR_TXSEND;
    for (unsigned i = 0; i < len; i++) {
        if (!wait(u, UCPD_SR_TXIS | UCPD_SR_TXMSGDISC | UCPD_SR_TXMSGABT) || !(u->SR & UCPD_SR_TXIS)) break;
        u->TXDR = b[i];
    }
    wait(u, UCPD_SR_TXMSGSENT | UCPD_SR_TXMSGDISC | UCPD_SR_TXMSGABT);
    u->ICR = UCPD_ICR_TXMSGSENTCF | UCPD_ICR_TXMSGDISCCF | UCPD_ICR_TXMSGABTCF | UCPD_ICR_TXUNDCF;
}

static uint32_t obj(const struct port *p, unsigned i) {
    const uint8_t *b = p->rx + 2 + 4 * i;
    return b[0] | b[1] << 8 | b[2] << 16 | (uint32_t)b[3] << 24;
}

// ---------------------------------------------------------------- J1 sink
static void request(unsigned ndo) {
    unsigned pos = 0, mv = 0, ma = 0;
    for (unsigned i = 0; i < ndo; i++) {
        uint32_t pdo = obj(&p1, i);
        unsigned v = (pdo >> 10 & 0x3FF) * 50;
        if (pdo >> 30 == 0 && v <= PD_MAX_MV && v >= mv) { pos = i + 1; mv = v; ma = (pdo & 0x3FF) * 10; }
    }
    if (!pos) return;  // PDO 1 is always fixed 5 V, so only a malformed message lands here
    s_req_mv = mv; s_req_ma = ma;
    // Object position, USB comms capable, no USB suspend, operating = max current = the PDO's.
    uint32_t rdo = (uint32_t)pos << 28 | 1u << 25 | 1u << 24 | (ma / 10) << 10 | ma / 10;
    send(UCPD1, SOP, HDR(2, 1, s_id, s_rev, 0), &rdo);
    s_id = (s_id + 1) & 7;
}

static void sink_receive(void) {
    unsigned h = p1.rx[0] | p1.rx[1] << 8, type = h & 0x1F, id = h >> 9 & 7, ndo = h >> 12 & 7;
    if (!ndo && type == 1) return;                   // GoodCRC for something we sent
    s_rev = h >> 6 & 3;
    send(UCPD1, SOP, HDR(1, 0, id, s_rev, 0), 0);    // GoodCRC
    if (h & 0x8000) return;                          // extended message: ignored
    if (ndo && type == 1 && p1.n >= 2 + 4 * ndo) request(ndo);      // Source_Capabilities
    else if (!ndo && type == 6) { pd_mv = s_req_mv; pd_ma = s_req_ma; }  // PS_RDY: contract live
    else if (!ndo && type == 13) { s_id = 0; send(UCPD1, SOP, HDR(3, 0, 0, s_rev, 0), 0); s_id = 1; }  // Soft_Reset
}

// ---------------------------------------------------------------- J2 source
static unsigned src_ma(void) { return j2_cable_ma == 50 ? 5000 : 3000; }

static void src_send(unsigned type, unsigned ndo, const uint32_t *o) {
    send(UCPD2, SOP, HDR(type, ndo, j2_id, 1, SRC), o);  // PD rev 2.0: the Pi 5 and every cable speak it
    j2_id = (j2_id + 1) & 7;
}

static void src_caps(void) {
    // Fixed 5 V, USB comms capable. ponytail: one PDO, the Pi 5 only asks for 5 V.
    uint32_t pdo = 1u << 26 | 100u << 10 | src_ma() / 10;
    src_send(1, 1, &pdo);
}

static void src_receive(void) {
    unsigned h = p2.rx[0] | p2.rx[1] << 8, type = h & 0x1F, id = h >> 9 & 7, ndo = h >> 12 & 7;
    bool cable = (UCPD2->RX_ORDSET & 7) == 1;  // SOP'
    if (!ndo && type == 1) return;
    send(UCPD2, cable ? SOP1 : SOP, HDR(1, 0, id, 1, cable ? 0 : SRC), 0);  // GoodCRC
    if (h & 0x8000 || p2.n < 2 + 4 * ndo) return;
    if (cable) {
        // Discover Identity ACK: VDM header, ID header, cert, product, cable VDO. A passive (3) or active (4)
        // cable plug gives its VBUS rating in cable VDO bits 6:5: 1 = 3 A, 2 = 5 A.
        uint32_t vdm = obj(&p2, 0), ptype = ndo >= 5 ? obj(&p2, 1) >> 27 & 7 : 0;
        if (type == 15 && ndo >= 5 && (vdm & 0x1F) == 1 && (vdm >> 6 & 3) == 1 && (ptype == 3 || ptype == 4))
            j2_cable_ma = (obj(&p2, 4) >> 5 & 3) == 2 ? 50 : 30;
        return;
    }
    if (ndo == 1 && type == 2) {                    // Request
        uint32_t rdo = obj(&p2, 0);
        if ((rdo >> 28 & 7) == 1 && (rdo >> 10 & 0x3FF) * 10 <= src_ma()) {
            src_send(3, 0, 0);                      // Accept. Already at 5 V, so PS_RDY follows at once.
            src_send(6, 0, 0);                      // PS_RDY
            pd_out_ma = src_ma(); j2_state = CONTRACT;
        } else src_send(4, 0, 0);                   // Reject
    } else if (!ndo && type == 7) src_caps();       // Get_Source_Cap
    else if (!ndo && type == 13) { j2_id = 0; src_send(3, 0, 0); pd_out_ma = 0; j2_caps_n = 0; j2_state = CAPS; }
}

// ---------------------------------------------------------------- shared
// 0 nothing, 1 a good message is in p->rx, 2 hard reset
static int rx(struct port *p) {
    UCPD_TypeDef *u = p->u;
    uint32_t sr = u->SR & u->IMR;
    int r = 0;
    if (sr & UCPD_SR_RXORDDET) { p->n = 0; u->ICR = UCPD_ICR_RXORDDETCF; }
    if (sr & UCPD_SR_RXNE) { uint8_t c = u->RXDR; if (p->n < sizeof p->rx) p->rx[p->n++] = c; }
    if (sr & UCPD_SR_RXHRSTDET) { u->ICR = UCPD_ICR_RXHRSTDETCF; r = 2; }
    if (sr & UCPD_SR_RXMSGEND) {
        if (!(u->SR & UCPD_SR_RXERR) && p->n >= 2) r = 1;
        u->ICR = UCPD_ICR_RXMSGENDCF | UCPD_ICR_RXOVRCF;
    }
    return r;
}

// Called from USB_UCPD1_2_IRQHandler, ahead of TinyUSB: a byte arrives every ~28 us.
// ponytail: a J2 transmit (~0.5 ms) can overrun a J1 receive that lands at the same moment. The source on
// J1 resends, so it costs a retry.
void pd_irq(void) {
    int r = rx(&p1);
    if (r == 1) sink_receive();
    if (r == 2) { pd_mv = pd_ma = 0; s_id = 0; }
    r = rx(&p2);
    if (r == 1) src_receive();
    if (r == 2) { pd_out_ma = 0; j2_id = 0; j2_caps_n = 0; if (j2_state == CONTRACT) j2_state = CAPS; }
    if (j2_kick == 1) {                              // Discover Identity, SOP', structured VDM 1.0, to the cable
        uint32_t vdm = 0xFF00u << 16 | 1u << 15 | 1;
        send(UCPD2, SOP1, HDR(15, 1, j2_cid, 1, 0), &vdm);
        j2_cid = (j2_cid + 1) & 7;
    } else if (j2_kick == 2) src_caps();
    j2_kick = 0;
}

static void ucpd_on(UCPD_TypeDef *u, uint32_t ordsets) {
    // HSI16 / 2 = 8 MHz; half-bit /14 = 286 kbit/s; ST's reference values for the rest.
    u->CFG1 = UCPD_CFG1_PSC_UCPDCLK_0 | 13u << UCPD_CFG1_HBITCLKDIV_Pos | 16u << UCPD_CFG1_IFRGAP_Pos
            | 7u << UCPD_CFG1_TRANSWIN_Pos | ordsets;
    u->CFG1 |= UCPD_CFG1_UCPDEN;
    u->IMR = UCPD_IMR_RXNEIE | UCPD_IMR_RXORDDETIE | UCPD_IMR_RXMSGENDIE | UCPD_IMR_RXHRSTDETIE;
}

void pd_init(void) {
    RCC->APBENR1 |= RCC_APBENR1_UCPD1EN | RCC_APBENR1_UCPD2EN;
    (void)RCC->APBENR1;
    ucpd_on(UCPD1, UCPD_CFG1_RXORDSETEN_0);            // SOP
    UCPD1->CR = UCPD_CR_ANAMODE | UCPD_CR_CCENABLE;   // Rd on both CC pins first...
    SYSCFG->CFGR1 |= SYSCFG_CFGR1_UCPD1_STROBE;        // ...then drop the dead-battery Rd, so VBUS stays up
    ucpd_on(UCPD2, UCPD_CFG1_RXORDSETEN_0 | UCPD_CFG1_RXORDSETEN_1);  // SOP and SOP'
    UCPD2->CR = UCPD_CR_ANASUBMODE | UCPD_CR_CCENABLE; // source, Rp 3 A on both
}

static void j2_detach(void) {
    for (unsigned cc = 1; cc <= 2; cc++) board_gpio_put(PIN_VCONN(cc), 1);
    UCPD2->CR = UCPD_CR_ANASUBMODE | UCPD_CR_CCENABLE;
    pd_out_ma = 0; j2_cable_ma = 0; j2_cc = 0; j2_try = 0; j2_state = DETACHED;
}

static void j2_poll(uint32_t now) {
    uint32_t sr = UCPD2->SR;
    // Source mode: 0 = Ra, 1 = Rd, 2 = open
    unsigned v1 = sr >> UCPD_SR_TYPEC_VSTATE_CC1_Pos & 3, v2 = sr >> UCPD_SR_TYPEC_VSTATE_CC2_Pos & 3;
    if (j2_state == DETACHED) {
        unsigned cc = v1 == 1 ? 1 : v2 == 1 ? 2 : 0;
        if (cc != j2_try) { j2_try = cc; j2_t = now; return; }
        if (!cc || now - j2_t < 150) return;      // tCCDebounce
        bool ra = (cc == 1 ? v2 : v1) == 0;       // Ra on the other CC: a cable that wants VCONN
        j2_cc = cc; j2_id = j2_cid = 0; j2_caps_n = 0; j2_t = now; j2_open_t = 0;
        // Rp and the PHY on the comms CC only. The other CC gets VCONN, so the UCPD lets go of it.
        UCPD2->CR = UCPD_CR_ANASUBMODE | (cc == 1 ? UCPD_CR_CCENABLE_0 : UCPD_CR_CCENABLE_1)
                  | (cc == 2 ? UCPD_CR_PHYCCSEL : 0) | UCPD_CR_PHYRXEN;
        if (ra) board_gpio_put(PIN_VCONN(3 - cc), 0);
        j2_state = ra ? CABLE : CAPS;
        return;
    }
    if ((j2_cc == 1 ? v1 : v2) == 2) {               // Rd gone. tPDDebounce, so BMC edges don't count.
        if (!j2_open_t) j2_open_t = now | 1;
        else if (now - j2_open_t >= 20) j2_detach();
        return;
    }
    j2_open_t = 0;
    if (j2_state == CABLE) {
        // tVCONNStable, then ask once. No answer by 200 ms: no e-marker, so 3 A.
        if (now - j2_t >= 50 && !j2_cid) { j2_kick = 1; NVIC_SetPendingIRQ(USB_UCPD1_2_IRQn); }
        if (j2_cable_ma || now - j2_t >= 200) { j2_state = CAPS; j2_t = now - 150; }
    } else if (j2_state == CAPS && j2_caps_n < 50 && now - j2_t >= 150) {  // tTypeCSendSourceCap, nCapsCount
        j2_t = now; j2_caps_n++;
        j2_kick = 2; NVIC_SetPendingIRQ(USB_UCPD1_2_IRQn);
    }
}

// A sink (the Pi) is on J2.
bool pd_out_attached(void) { return j2_state != DETACHED; }

// Main loop. J1: aim the PHY at whichever CC sees the source's Rp; Rp gone drops the contract.
void pd_poll(void) {
    uint32_t sr = UCPD1->SR;
    unsigned cc1 = sr >> UCPD_SR_TYPEC_VSTATE_CC1_Pos & 3, cc2 = sr >> UCPD_SR_TYPEC_VSTATE_CC2_Pos & 3;
    if (!cc1 && !cc2) { UCPD1->CR &= ~UCPD_CR_PHYRXEN; pd_mv = pd_ma = 0; s_id = 0; }
    else if (!(UCPD1->CR & UCPD_CR_PHYRXEN))
        UCPD1->CR = (UCPD1->CR & ~UCPD_CR_PHYCCSEL) | (cc2 > cc1 ? UCPD_CR_PHYCCSEL : 0) | UCPD_CR_PHYRXEN;
    j2_poll(board_millis());
}
