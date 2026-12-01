#ifndef SMARTDRIVE_STM32_BOARD_H
#define SMARTDRIVE_STM32_BOARD_H

#include "stm32c031xx.h"

#include <stdbool.h>

#define BOARD_CLOCK_HZ 48000000U

static inline uint32_t board_lock(void)
{
    const uint32_t key = __get_PRIMASK();
    __disable_irq();
    return key;
}

static inline void board_unlock(uint32_t key)
{
    __set_PRIMASK(key);
}

static inline void board_pin_write(GPIO_TypeDef *port, unsigned pin, bool high)
{
    port->BSRR = 1UL << (pin + (high ? 0U : 16U));
}

static inline void board_pin_mode(GPIO_TypeDef *port, unsigned pin, uint32_t mode)
{
    const unsigned shift = pin * 2U;
    port->MODER = (port->MODER & ~(UINT32_C(3) << shift)) | (mode << shift);
}

static inline void board_pin_af(GPIO_TypeDef *port, unsigned pin, uint32_t af)
{
    const unsigned shift = (pin % 8U) * 4U;
    port->AFR[pin / 8U] = (port->AFR[pin / 8U] & ~(UINT32_C(15) << shift)) | (af << shift);
    board_pin_mode(port, pin, 2U);
}
#endif
