#include "control_timer.h"

#include "board.h"
#include "encoder_hal.h"
#include "motor_hal.h"

enum { PERIOD_CYCLES = BOARD_CLOCK_HZ / CONTROL_HZ, WORK_BUDGET_CYCLES = PERIOD_CYCLES * 8U / 10U };

static RobotSafety *controlled_robot;
static volatile ControlTiming timing;
static volatile ControlTimingFaults fault_detail;
static volatile uint32_t last_irq;
static float previous_pwm[ROBOT_CHANNELS];
static volatile uint16_t latest_counts[ROBOT_CHANNELS];

static void timing_trip(uint32_t flags, uint32_t cycles)
{
    motor_hal_stop();
    timing.healthy = false;
    ++timing.faults;
    fault_detail.period_faults += (flags & CONTROL_FAULT_PERIOD) != 0U;
    fault_detail.budget_faults += (flags & CONTROL_FAULT_BUDGET) != 0U;
    fault_detail.pending_faults += (flags & CONTROL_FAULT_PENDING) != 0U;
    fault_detail.missing_faults += (flags & CONTROL_FAULT_MISSING) != 0U;
    fault_detail.last_tick = timing.ticks;
    fault_detail.last_cycles = cycles;
    fault_detail.last_flags = flags;
    previous_pwm[0] = 0.0f;
    previous_pwm[1] = 0.0f;
    robot_trip(controlled_robot, ROBOT_FAULT_TIMING);
}

static bool check_work(uint32_t start)
{
    const uint32_t work = control_elapsed(start, SysTick->VAL);
    if (work > timing.max_work_cycles) {
        timing.max_work_cycles = work;
    }
    const uint32_t flags = (work > WORK_BUDGET_CYCLES ? CONTROL_FAULT_BUDGET : 0U) |
                           (TIM14->SR & TIM_SR_UIF ? CONTROL_FAULT_PENDING : 0U);
    if (flags != 0U) {
        timing_trip(flags, work);
        return false;
    }
    return true;
}

void control_timer_start(RobotSafety *robot)
{
    controlled_robot = robot;
    RCC->APBENR2 |= RCC_APBENR2_TIM14EN;
    (void)RCC->APBENR2;
    board_pin_write(GPIOA, 5U, false);
    board_pin_mode(GPIOA, 5U, 1U); /* LD4 / logic analyzer tick marker */
    SysTick->LOAD = CONTROL_SYSTICK_MASK;
    SysTick->VAL = 0U;
    SysTick->CTRL = SysTick_CTRL_ENABLE_Msk | SysTick_CTRL_CLKSOURCE_Msk;

    TIM14->PSC = 479U;
    TIM14->ARR = 999U; /* 48 MHz / 480 / 1000 = 100 Hz */
    TIM14->EGR = TIM_EGR_UG;
    TIM14->SR = 0U;
    TIM14->DIER = TIM_DIER_UIE;
    NVIC_SetPriority(TIM14_IRQn, 1U);
    NVIC_EnableIRQ(TIM14_IRQn);
    /* Read after SysTick has reloaded so the first interval has a valid origin. */
    last_irq = SysTick->VAL;
    TIM14->CR1 = TIM_CR1_CEN;
}

void TIM14_IRQHandler(void)
{
    if (!(TIM14->SR & TIM_SR_UIF)) {
        return;
    }
    const uint32_t start = SysTick->VAL;
    TIM14->SR = 0U;
    const uint32_t period = control_elapsed(last_irq, start);
    last_irq = start;
    ++timing.ticks;
    board_pin_write(GPIOA, 5U, (timing.ticks & 1U) != 0U);
    if (timing.min_period_cycles == 0U || period < timing.min_period_cycles) {
        timing.min_period_cycles = period;
    }
    if (period > timing.max_period_cycles) {
        timing.max_period_cycles = period;
    }
    if (!control_interval_ok(period, PERIOD_CYCLES)) {
        timing_trip(CONTROL_FAULT_PERIOD, period);
        return;
    }

    uint16_t counts[ROBOT_CHANNELS];
    /* A foreground disable or zero command may have cut one or both outputs. */
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        if (controlled_robot->pwm[i] == 0.0f) {
            previous_pwm[i] = 0.0f;
        }
    }
    encoder_hal_sample(counts, previous_pwm);
    latest_counts[0] = counts[0];
    latest_counts[1] = counts[1];
    robot_step(controlled_robot, counts);
    if (!check_work(start)) {
        return;
    }
    if (controlled_robot->faults != 0U) {
        motor_hal_stop();
    } else {
        motor_hal_apply(controlled_robot->pwm);
    }
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        previous_pwm[i] = controlled_robot->pwm[i];
    }
    if (!check_work(start)) {
        return;
    }
    timing.healthy = true;
    ++timing.healthy_ticks;
}

void control_timer_poll(void)
{
    const uint32_t limit = PERIOD_CYCLES * 12U / 10U;
    const uint32_t origin = last_irq;
    if (control_elapsed(origin, SysTick->VAL) <= limit) {
        return;
    }

    /* The ISR may have updated last_irq since the fast-path check. */
    const uint32_t key = board_lock();
    const uint32_t elapsed = control_elapsed(last_irq, SysTick->VAL);
    if (elapsed > limit &&
        (!(controlled_robot->faults & ROBOT_FAULT_TIMING) || timing.healthy)) {
        timing_trip(CONTROL_FAULT_MISSING, elapsed);
    }
    board_unlock(key);
}

ControlTiming control_timer_status(void)
{
    return timing;
}

ControlTimingFaults control_timer_faults(void)
{
    return fault_detail;
}

void control_timer_latest_counts(uint16_t counts[ROBOT_CHANNELS])
{
    counts[0] = latest_counts[0];
    counts[1] = latest_counts[1];
}
