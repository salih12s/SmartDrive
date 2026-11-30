#include "state_machine.h"

bool state_transition(MotorState *state, MotorEvent event)
{
    if (event == MOTOR_TRIP) {
        *state = MOTOR_FAULT;
        return true;
    }
    switch (*state) {
    case MOTOR_DISABLED:
        if (event == MOTOR_ENABLE) {
            *state = MOTOR_ENABLED;
            return true;
        }
        break;
    case MOTOR_ENABLED:
        if (event == MOTOR_DISABLE) {
            *state = MOTOR_DISABLED;
            return true;
        }
        break;
    case MOTOR_FAULT:
        if (event == MOTOR_RESET) {
            *state = MOTOR_DISABLED;
            return true;
        }
        break;
    }
    return false;
}

const char *motor_state_name(MotorState state)
{
    switch (state) {
    case MOTOR_DISABLED: return "disabled";
    case MOTOR_ENABLED: return "enabled";
    case MOTOR_FAULT: return "fault";
    }
    return "invalid";
}
