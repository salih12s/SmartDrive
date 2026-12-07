#ifndef SMARTDRIVE_CONTROL_TIMER_H
#define SMARTDRIVE_CONTROL_TIMER_H

#include "robot_safety.h"

#define CONTROL_HZ 100U
#define CONTROL_SYSTICK_MASK 0x00ffffffU

typedef struct {
    uint32_t ticks;
    uint32_t healthy_ticks;
    uint32_t faults;
    uint32_t min_period_cycles;
    uint32_t max_period_cycles;
    uint32_t max_work_cycles;
    bool healthy;
} ControlTiming;

typedef struct {
    uint32_t period_faults;
    uint32_t budget_faults;
    uint32_t pending_faults;
    uint32_t missing_faults;
    uint32_t last_tick;
    uint32_t last_cycles;
    uint32_t last_flags;
} ControlTimingFaults;

enum {
    CONTROL_FAULT_PERIOD = 1U << 0,
    CONTROL_FAULT_BUDGET = 1U << 1,
    CONTROL_FAULT_PENDING = 1U << 2,
    CONTROL_FAULT_MISSING = 1U << 3,
};

/* SysTick runs down and wraps at 24 bits. */
static inline uint32_t control_elapsed(uint32_t before, uint32_t now)
{
    return (before - now) & CONTROL_SYSTICK_MASK;
}

static inline bool control_interval_ok(uint32_t cycles, uint32_t nominal)
{
    return cycles >= nominal - nominal / 20U && cycles <= nominal + nominal / 20U;
}

void control_timer_start(RobotSafety *robot);
/* Foreground only. The slow path acquires its own interrupt lock. */
void control_timer_poll(void);
/* Read coherent snapshots with interrupts masked. */
ControlTiming control_timer_status(void);
ControlTimingFaults control_timer_faults(void);
void control_timer_latest_counts(uint16_t counts[ROBOT_CHANNELS]);

#endif
