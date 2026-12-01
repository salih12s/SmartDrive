#ifndef SMARTDRIVE_TEST_STM32C031XX_H
#define SMARTDRIVE_TEST_STM32C031XX_H

#include <stdint.h>

/* Register fields touched by board.h and control_timer.c in the native tests. */
typedef struct { uint32_t BSRR, MODER, AFR[2]; } GPIO_TypeDef;
typedef struct { uint32_t APBENR2; } RCC_TypeDef;
typedef struct { uint32_t PSC, ARR, EGR, SR, DIER, CR1, CNT; } TIM_TypeDef;
typedef struct { uint32_t LOAD, VAL, CTRL; } SysTick_Type;

extern GPIO_TypeDef test_gpioa;
extern RCC_TypeDef test_rcc;
extern TIM_TypeDef test_tim14;
extern SysTick_Type test_systick;
extern uint32_t test_primask;

#define GPIOA (&test_gpioa)
#define RCC (&test_rcc)
#define TIM14 (&test_tim14)
#define SysTick (&test_systick)
#define RCC_APBENR2_TIM14EN 1U
#define SysTick_CTRL_ENABLE_Msk 1U
#define SysTick_CTRL_CLKSOURCE_Msk 4U
#define TIM_EGR_UG 1U
#define TIM_DIER_UIE 1U
#define TIM_SR_UIF 1U
#define TIM_CR1_CEN 1U

enum { TIM14_IRQn };

static inline void NVIC_SetPriority(int irq, unsigned priority) { (void)irq; (void)priority; }
static inline void NVIC_EnableIRQ(int irq) { (void)irq; }
static inline uint32_t __get_PRIMASK(void) { return test_primask; }
static inline void __disable_irq(void) { test_primask = 1U; }
static inline void __set_PRIMASK(uint32_t value) { test_primask = value; }

#endif
