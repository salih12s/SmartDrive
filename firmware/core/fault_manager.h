#ifndef SMARTDRIVE_FAULT_MANAGER_H
#define SMARTDRIVE_FAULT_MANAGER_H

#include <stdbool.h>
#include <stdint.h>

typedef enum {
    FAULT_NONE = 0,
    FAULT_CONFIG = 1U << 0,
    FAULT_TARGET = 1U << 1,
    FAULT_ENCODER = 1U << 2,
    FAULT_TIMING = 1U << 3,
    FAULT_TIMEOUT = 1U << 4,
    FAULT_PID = 1U << 5,
    FAULT_STALL = 1U << 6,
    FAULT_DIRECTION = 1U << 7
} FaultCode;

typedef struct { uint32_t flags; } FaultManager;

void fault_latch(FaultManager *faults, FaultCode code);
bool fault_active(const FaultManager *faults);
void fault_clear(FaultManager *faults);

#endif
