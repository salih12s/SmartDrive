#include "board.h"
#include "control_timer.h"
#include "encoder_hal.h"
#include "motor_hal.h"

#include <stdio.h>
#include <string.h>

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #condition); \
        return 1; \
    } \
} while (0)

GPIO_TypeDef test_gpioa;
RCC_TypeDef test_rcc;
TIM_TypeDef test_tim14;
SysTick_Type test_systick;
uint32_t test_primask;

enum { PERIOD = BOARD_CLOCK_HZ / CONTROL_HZ, BUDGET = PERIOD * 8 / 10 };
static bool gated;
static unsigned applied;
static uint32_t sample_cycles;
static uint32_t apply_cycles;
static bool pending_during_sample;

void TIM14_IRQHandler(void);

static void advance(uint32_t cycles)
{
    SysTick->VAL = (SysTick->VAL - cycles) & CONTROL_SYSTICK_MASK;
}

void encoder_hal_sample(uint16_t counts[ROBOT_CHANNELS], const float previous_pwm[ROBOT_CHANNELS])
{
    (void)previous_pwm;
    counts[0] = counts[1] = 0U;
    advance(sample_cycles);
    if (pending_during_sample) {
        TIM14->SR |= TIM_SR_UIF;
    }
}

void motor_hal_apply(const float pwm[ROBOT_CHANNELS])
{
    gated = pwm[0] != 0.0f || pwm[1] != 0.0f;
    ++applied;
    advance(apply_cycles);
}

void motor_hal_stop(void)
{
    gated = false;
}

static void irq_at(uint32_t tick, uint32_t delay)
{
    SysTick->VAL = (0U - tick * PERIOD - delay) & CONTROL_SYSTICK_MASK;
    TIM14->SR = TIM_SR_UIF;
    TIM14_IRQHandler();
}

int main(int argc, char **argv)
{
    CHECK(argc == 2);
    RobotSafety robot;
    const MotorConfig config = {
        .pid = {.mode = PID_MODE_PI, .kp = 0.035f, .ki = 0.24f},
        .counts_per_rev = 2048,
        .max_delta_counts = 50,
        .max_target_rpm = 80.0f,
        .reversal_rpm = 3.0f,
    };
    robot_init(&robot, config);
    control_timer_start(&robot);
    irq_at(1, 0);
    irq_at(2, 0);
    CHECK(control_timer_status().healthy && robot_enable(&robot));
    CHECK(robot_target(&robot, 25.0f, -25.0f));
    irq_at(3, 0);
    CHECK(gated && applied == 3U);

    uint32_t expected;
    if (strcmp(argv[1], "period") == 0) {
        irq_at(4, PERIOD / 20 + 1);
        expected = CONTROL_FAULT_PERIOD;
    } else if (strcmp(argv[1], "budget") == 0) {
        sample_cycles = BUDGET + 1;
        irq_at(4, 0);
        CHECK(applied == 3U);
        expected = CONTROL_FAULT_BUDGET;
    } else if (strcmp(argv[1], "apply") == 0) {
        sample_cycles = BUDGET - 1;
        apply_cycles = 2;
        irq_at(4, 0);
        CHECK(applied == 4U && control_timer_status().max_work_cycles == BUDGET + 1);
        expected = CONTROL_FAULT_BUDGET;
    } else if (strcmp(argv[1], "pending") == 0) {
        pending_during_sample = true;
        irq_at(4, 0);
        CHECK(applied == 3U);
        expected = CONTROL_FAULT_PENDING;
    } else {
        CHECK(strcmp(argv[1], "missing") == 0);
        advance(PERIOD * 12 / 10);
        control_timer_poll();
        CHECK(gated && control_timer_status().faults == 0 && test_primask == 0);
        advance(1);
        control_timer_poll();
        control_timer_poll();
        CHECK(test_primask == 0 && control_timer_faults().last_tick == 3U);
        expected = CONTROL_FAULT_MISSING;
    }

    const ControlTiming timing = control_timer_status();
    const ControlTimingFaults fault = control_timer_faults();
    CHECK(robot.faults == ROBOT_FAULT_TIMING && !timing.healthy && !gated);
    CHECK(timing.faults == 1U && fault.last_flags == expected);
    CHECK(timing.healthy_ticks == 3U);
    CHECK(fault.period_faults == (unsigned)(expected == CONTROL_FAULT_PERIOD));
    CHECK(fault.budget_faults == (unsigned)(expected == CONTROL_FAULT_BUDGET));
    CHECK(fault.pending_faults == (unsigned)(expected == CONTROL_FAULT_PENDING));
    CHECK(fault.missing_faults == (unsigned)(expected == CONTROL_FAULT_MISSING));
    return 0;
}
