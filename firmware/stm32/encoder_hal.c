#include "encoder_hal.h"

#if SMARTDRIVE_SYNTHETIC_ENCODER

/* Virtual feedback only: a deterministic first-order model, 100 RPM per full duty. */
static float rpm[ROBOT_CHANNELS];
static float residual[ROBOT_CHANNELS];
static uint16_t counter[ROBOT_CHANNELS];

void encoder_hal_init(void)
{
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        rpm[i] = 0.0f;
        residual[i] = 0.0f;
        counter[i] = 65530U;
    }
}

void encoder_hal_sample(uint16_t counts[ROBOT_CHANNELS], const float previous_pwm[ROBOT_CHANNELS])
{
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        rpm[i] += (100.0f * previous_pwm[i] - rpm[i]) * 0.04f;
        residual[i] += rpm[i] * (ENCODER_COUNTS_PER_REV * MOTOR_DT_S / 60.0f);
        const int32_t whole = (int32_t)residual[i];
        residual[i] -= (float)whole;
        counter[i] = (uint16_t)((int32_t)counter[i] + whole);
        counts[i] = counter[i];
    }
}

#else

#include "board.h"

static void encoder_init_timer(TIM_TypeDef *timer)
{
    timer->PSC = 0U;
    timer->ARR = UINT16_MAX;
    /* Direct TI1/TI2 inputs, four consecutive samples at fCK_INT. */
    timer->CCMR1 = TIM_CCMR1_CC1S_0 | TIM_CCMR1_CC2S_0 | TIM_CCMR1_IC1F_1 | TIM_CCMR1_IC2F_1;
    timer->CCER = TIM_CCER_CC1E | TIM_CCER_CC2E;
    timer->SMCR = TIM_SMCR_SMS_0 | TIM_SMCR_SMS_1; /* Quadrature mode 3: count on both inputs. */
    timer->EGR = TIM_EGR_UG;
    timer->CR1 = TIM_CR1_CEN;
}

void encoder_hal_init(void)
{
    RCC->APBENR2 |= RCC_APBENR2_TIM1EN;
    RCC->APBENR1 |= RCC_APBENR1_TIM3EN;
    (void)RCC->APBENR2;
    (void)RCC->APBENR1;
    board_pin_af(GPIOA, 8U, 2U); /* TIM1_CH1 */
    board_pin_af(GPIOA, 9U, 2U); /* TIM1_CH2 */
    board_pin_af(GPIOB, 4U, 1U); /* TIM3_CH1 */
    board_pin_af(GPIOB, 5U, 1U); /* TIM3_CH2 */
    encoder_init_timer(TIM1);
    encoder_init_timer(TIM3);
}

void encoder_hal_sample(uint16_t counts[ROBOT_CHANNELS], const float previous_pwm[ROBOT_CHANNELS])
{
    (void)previous_pwm;
    counts[0] = (uint16_t)TIM1->CNT;
    counts[1] = (uint16_t)TIM3->CNT;
}

#endif
