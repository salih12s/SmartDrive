#include "motor_hal.h"

#include "board.h"
#include <math.h>

enum { PWM_HZ = 20000U, PWM_COUNTS = BOARD_CLOCK_HZ / PWM_HZ, ENABLE_MASK = 3U };

static void pwm_init(TIM_TypeDef *timer)
{
    timer->PSC = 0U;
    timer->ARR = PWM_COUNTS - 1U;
    timer->CCR1 = 0U;
    timer->CCMR1 = TIM_CCMR1_OC1M_2 | TIM_CCMR1_OC1M_1 | TIM_CCMR1_OC1PE; /* PWM mode 1 */
    timer->CCER = TIM_CCER_CC1E;
    timer->BDTR = TIM_BDTR_MOE; /* TIM16/17 both gate the output with MOE. */
    timer->EGR = TIM_EGR_UG;
    timer->CR1 = TIM_CR1_ARPE | TIM_CR1_CEN;
}

void motor_hal_init(void)
{
    /* Load the safe output latch before switching the pads to output mode. */
    GPIOB->BSRR = ENABLE_MASK << 16U;
    GPIOA->BSRR = ENABLE_MASK << 16U;
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        board_pin_mode(GPIOB, i, 1U); /* PB0 / PB1: active-high EN */
        board_pin_mode(GPIOA, i, 1U); /* PA0 / PA1: direction */
    }

    RCC->APBENR2 |= RCC_APBENR2_TIM16EN | RCC_APBENR2_TIM17EN;
    (void)RCC->APBENR2;
    pwm_init(TIM16);
    pwm_init(TIM17);
    board_pin_af(GPIOA, 6U, 5U); /* TIM16_CH1 */
    board_pin_af(GPIOA, 7U, 5U); /* TIM17_CH1 */
}

void motor_hal_stop(void)
{
    GPIOB->BSRR = ENABLE_MASK << 16U;
    TIM16->CCR1 = 0U;
    TIM17->CCR1 = 0U;
}

void motor_hal_apply(const float pwm[ROBOT_CHANNELS])
{
    if (!isfinite(pwm[0]) || !isfinite(pwm[1]) ||
        fabsf(pwm[0]) > 1.0f || fabsf(pwm[1]) > 1.0f) {
        motor_hal_stop();
        return;
    }

    uint32_t enabled = 0U;
    TIM_TypeDef *const timers[] = {TIM16, TIM17};
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        const uint32_t duty = (uint32_t)(fabsf(pwm[i]) * (float)PWM_COUNTS);
        if (duty == 0U) {
            board_pin_write(GPIOB, i, false);
        } else {
            /* The control core provides a coast interval before reversing direction. */
            board_pin_write(GPIOA, i, pwm[i] > 0.0f);
            enabled |= 1UL << i;
        }
        timers[i]->CCR1 = duty;
    }
    GPIOB->BSRR = enabled | ((ENABLE_MASK & ~enabled) << 16U);
}
