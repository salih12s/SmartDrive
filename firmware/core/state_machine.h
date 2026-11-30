#ifndef SMARTDRIVE_STATE_MACHINE_H
#define SMARTDRIVE_STATE_MACHINE_H

#include <stdbool.h>

typedef enum { MOTOR_DISABLED, MOTOR_ENABLED, MOTOR_FAULT } MotorState;
typedef enum { MOTOR_ENABLE, MOTOR_DISABLE, MOTOR_TRIP, MOTOR_RESET } MotorEvent;

bool state_transition(MotorState *state, MotorEvent event);
const char *motor_state_name(MotorState state);

#endif
