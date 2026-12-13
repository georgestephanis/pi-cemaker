// board.c: clocks, GPIO, I2C1, SysTick and USB for hw-v2. Bare CMSIS registers, no HAL.
#include "stm32g0xx.h"
#include "board.h"
#include "power_mgr.h"
#include "tusb.h"

static volatile uint32_t s_ms;

void SysTick_Handler(void) { s_ms++; }
void USB_UCPD1_2_IRQHandler(void) { pd_irq(); tusb_int_handler(0, true); }
uint32_t board_millis(void) { return s_ms; }
uint32_t tusb_time_millis_api(void) { return s_ms; }

// The startup file calls this before main. Clocks are set in board_init().
void SystemInit(void) {}

static GPIO_TypeDef *port(unsigned pin) { return pin < 16 ? GPIOA : GPIOB; }

void board_gpio_put(unsigned pin, bool high) {
    port(pin)->BSRR = high ? 1u << (pin % 16) : 1u << (pin % 16 + 16);
}

bool board_gpio_get(unsigned pin) { return port(pin)->IDR & (1u << (pin % 16)); }

// mode: 0 in, 1 out, 2 AF, 3 analog
static void pin_mode(unsigned pin, unsigned mode) {
    unsigned n = pin % 16;
    port(pin)->MODER = (port(pin)->MODER & ~(3u << 2 * n)) | mode << 2 * n;
}

static void clock_init(void) {
    // HSI16 -> PLL: /1 x8 = 128 MHz VCO, R /2 = 64 MHz SYSCLK. Two wait states at 64 MHz.
    // Clear EMPTY too: it latches at power-on, so a chip first powered blank and flashed over SWD
    // would otherwise boot the ROM bootloader on every reset until a full power cycle.
    FLASH->ACR = (FLASH->ACR & ~(FLASH_ACR_LATENCY | FLASH_ACR_PROGEMPTY)) | FLASH_ACR_LATENCY_1 | FLASH_ACR_PRFTEN;
    while ((FLASH->ACR & FLASH_ACR_LATENCY) != FLASH_ACR_LATENCY_1) {}
    RCC->PLLCFGR = RCC_PLLCFGR_PLLSRC_HSI | 8u << RCC_PLLCFGR_PLLN_Pos
                 | 1u << RCC_PLLCFGR_PLLR_Pos | RCC_PLLCFGR_PLLREN;
    RCC->CR |= RCC_CR_PLLON;
    while (!(RCC->CR & RCC_CR_PLLRDY)) {}
    RCC->CFGR = (RCC->CFGR & ~RCC_CFGR_SW) | RCC_CFGR_SW_1;
    while ((RCC->CFGR & RCC_CFGR_SWS) != RCC_CFGR_SWS_1) {}

    // USB runs from HSI48 (CCIPR2.USBSEL resets to HSI48), trimmed to USB SOF by the CRS.
    RCC->CR |= RCC_CR_HSI48ON;
    while (!(RCC->CR & RCC_CR_HSI48RDY)) {}
    SysTick_Config(64000);  // 1 ms
}

static void i2c_init(void) {
    RCC->APBENR1 |= RCC_APBENR1_I2C1EN;
    GPIOB->OTYPER |= 1u << 6 | 1u << 7;                                     // open-drain, board pull-ups
    GPIOB->AFR[0] = (GPIOB->AFR[0] & ~(0xFFu << 24)) | 6u << 24 | 6u << 28;  // AF6
    pin_mode(BOARD_PIN(1, 6), 2);
    pin_mode(BOARD_PIN(1, 7), 2);
    I2C1->TIMINGR = 0x70421F27;  // 100 kHz from 64 MHz PCLK
    I2C1->CR1 = I2C_CR1_PE;
}

// Wait for an ISR flag. Returns false on NACK or after ~10 ms.
static bool i2c_wait(uint32_t flag) {
    uint32_t t0 = s_ms;
    while (!(I2C1->ISR & flag)) {
        if (I2C1->ISR & I2C_ISR_NACKF || s_ms - t0 > 10) {
            I2C1->ICR = I2C_ICR_NACKCF;
            I2C1->CR2 = I2C_CR2_STOP;
            I2C1->CR1 = 0;  // reset the peripheral state after a stuck transfer
            I2C1->CR1 = I2C_CR1_PE;
            return false;
        }
    }
    return true;
}

bool board_i2c_write(uint8_t addr, uint8_t reg, uint8_t val) {
    I2C1->CR2 = addr << 1 | 2u << I2C_CR2_NBYTES_Pos | I2C_CR2_AUTOEND | I2C_CR2_START;
    if (!i2c_wait(I2C_ISR_TXIS)) return false;
    I2C1->TXDR = reg;
    if (!i2c_wait(I2C_ISR_TXIS)) return false;
    I2C1->TXDR = val;
    if (!i2c_wait(I2C_ISR_STOPF)) return false;
    I2C1->ICR = I2C_ICR_STOPCF;
    return true;
}

bool board_i2c_read(uint8_t addr, uint8_t reg, uint8_t *buf, unsigned n) {
    I2C1->CR2 = addr << 1 | 1u << I2C_CR2_NBYTES_Pos | I2C_CR2_START;
    if (!i2c_wait(I2C_ISR_TXIS)) return false;
    I2C1->TXDR = reg;
    if (!i2c_wait(I2C_ISR_TC)) return false;
    I2C1->CR2 = addr << 1 | I2C_CR2_RD_WRN | n << I2C_CR2_NBYTES_Pos | I2C_CR2_AUTOEND | I2C_CR2_START;
    for (unsigned i = 0; i < n; i++) {
        if (!i2c_wait(I2C_ISR_RXNE)) return false;
        buf[i] = I2C1->RXDR;
    }
    if (!i2c_wait(I2C_ISR_STOPF)) return false;
    I2C1->ICR = I2C_ICR_STOPCF;
    return true;
}

void board_init(void) {
    clock_init();
    RCC->IOPENR |= RCC_IOPENR_GPIOAEN | RCC_IOPENR_GPIOBEN;
    // PD1/PD3 (UCPD2 DBCC) float, so drop UCPD2's dead-battery Rd off J2's CC pins. UCPD1 keeps its Rd until pd_init().
    RCC->APBENR2 |= RCC_APBENR2_SYSCFGEN;
    (void)RCC->APBENR2;  // read back: covers the clock-enable delay
    SYSCFG->CFGR1 |= SYSCFG_CFGR1_UCPD2_STROBE;

    // 5V_EN: hw-v2's R11 pulls it up; hw-v3's pulls it down, so the Pi stays off until this line runs.
    board_gpio_put(PIN_5V_EN, 1);
    pin_mode(PIN_5V_EN, 1);
    board_gpio_put(PIN_PWR_BTN, 0);  // Q1 off, PWR_BTN released
    pin_mode(PIN_PWR_BTN, 1);
    board_gpio_put(PIN_LED_PWR, 1);
    pin_mode(PIN_LED_PWR, 1);
    pin_mode(PIN_LED_BAT, 1);
    pin_mode(PIN_LED_FAULT, 1);
    GPIOB->PUPDR |= 1u << 2 * (PIN_USER_BTN % 16);  // pull-up
    pin_mode(PIN_USER_BTN, 0);
    // VCONN gates PA15/PB3 (Q2/Q3, low = on): latched high (off) before they become outputs. pd.c drives them.
    board_gpio_put(BOARD_PIN(0, 15), 1);
    pin_mode(BOARD_PIN(0, 15), 1);
    board_gpio_put(BOARD_PIN(1, 3), 1);
    pin_mode(BOARD_PIN(1, 3), 1);

    i2c_init();

    // USB: PA11/PA12 stay analog. ponytail: no SYSCFG remap, PA11/PA12 are the pins' default function.
    RCC->APBENR1 |= RCC_APBENR1_USBEN | RCC_APBENR1_CRSEN | RCC_APBENR1_PWREN;
    (void)RCC->APBENR1;
    PWR->CR2 |= PWR_CR2_USV;
    CRS->CR |= CRS_CR_AUTOTRIMEN | CRS_CR_CEN;  // CRS resets to SOF sync
    pd_init();
    NVIC_EnableIRQ(USB_UCPD1_2_IRQn);

    // SW1 held at power-up: straight to the ROM bootloader, so a bricked app can still be reflashed.
    for (volatile uint32_t i = 0; i < 6400; i++) {}  // ~0.2 ms for the pull-up to settle
    if (!board_gpio_get(PIN_USER_BTN)) board_enter_dfu();
}

// IWDG from the 32 kHz LSI: /32 = 1 kHz, reload 1000 = 1 s. Once started it can't be stopped.
void board_watchdog_start(void) {
    RCC->APBENR1 |= RCC_APBENR1_DBGEN;
    DBG->APBFZ1 |= DBG_APB_FZ1_DBG_IWDG_STOP;  // freeze it at a breakpoint, like the RP2040's pause_on_debug
    IWDG->KR = 0xCCCC;  // start (also turns on the LSI)
    IWDG->KR = 0x5555;  // unlock PR/RLR
    IWDG->PR = 3;
    IWDG->RLR = 1000;
    while (IWDG->SR) {}
    IWDG->KR = 0xAAAA;
}

void board_watchdog_kick(void) { IWDG->KR = 0xAAAA; }
void board_sleep(void) { __WFI(); }

// Jump to the ROM bootloader (USB DFU) at 0x1FFF0000. (verify on hardware)
void board_enter_dfu(void) {
    // The IWDG keeps running in the bootloader. Stretch it to its ~32 s maximum (/256, 4095) for the flash.
    // ponytail: DFU idle past that resets back into the app, which is harmless.
    if (RCC->CSR & RCC_CSR_LSIRDY) {  // only once started: SR never clears with the LSI off
        IWDG->KR = 0x5555;
        IWDG->PR = 6;
        IWDG->RLR = 4095;
        while (IWDG->SR) {}
        IWDG->KR = 0xAAAA;
    }
    USB_DRD_FS->BCDR &= ~USB_BCDR_DPPU;  // drop off the bus so the host re-enumerates
    for (volatile uint32_t i = 0; i < 640000; i++) {}  // ~20 ms
    __disable_irq();
    SysTick->CTRL = 0;
    NVIC->ICER[0] = 0xFFFFFFFF;
    NVIC->ICPR[0] = 0xFFFFFFFF;
    RCC->CFGR &= ~RCC_CFGR_SW;  // back to HSI16
    while (RCC->CFGR & RCC_CFGR_SWS) {}
    RCC->CR &= ~RCC_CR_PLLON;
    RCC->APBENR2 |= RCC_APBENR2_SYSCFGEN;
    SYSCFG->CFGR1 = (SYSCFG->CFGR1 & ~SYSCFG_CFGR1_MEM_MODE) | SYSCFG_CFGR1_MEM_MODE_0;  // system flash at 0
    const uint32_t *rom = (const uint32_t *)0x1FFF0000;
    __set_MSP(rom[0]);
    __enable_irq();
    ((void (*)(void))rom[1])();
    while (1) {}
}
