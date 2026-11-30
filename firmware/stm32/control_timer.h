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
/* Call poll and read timing from the foreground with interrupts masked. */
void control_timer_poll(void);
ControlTiming control_timer_status(void);

#endif
