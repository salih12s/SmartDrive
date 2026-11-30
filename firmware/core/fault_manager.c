#include "fault_manager.h"

void fault_latch(FaultManager *faults, FaultCode code)
{
    faults->flags |= (uint32_t)code;
}

bool fault_active(const FaultManager *faults)
{
    return faults->flags != FAULT_NONE;
}

void fault_clear(FaultManager *faults)
{
    faults->flags = FAULT_NONE;
}
