#ifndef SMARTDRIVE_MOTOR_CONTROL_H
#define SMARTDRIVE_MOTOR_CONTROL_H

#include "encoder.h"
#include "fault_manager.h"
#include "pid.h"
#include "state_machine.h"

#define MOTOR_DT_S 0.01f
#define MOTOR_TIMEOUT_TICKS 50U

typedef struct {
    PidConfig pid;
    uint16_t counts_per_rev;
    uint16_t max_delta_counts;
    float max_target_rpm;
    float reversal_rpm;
} MotorConfig;

/* One instance per motor. Call APIs from the same execution context. */
typedef struct {
    MotorConfig config;
    Pid pid;
    Encoder encoder;
    FaultManager faults;
    MotorState state;
    uint16_t command_age_ticks;
    uint16_t movement_ticks;
    uint16_t stall_ticks;
    uint16_t wrong_direction_ticks;
    bool configured;
    bool feedback_ok;
    float target_rpm;
    float measured_rpm;
    float pwm;
} Motor;

bool motor_init(Motor *motor, MotorConfig config);
bool motor_enable(Motor *motor);
void motor_disable(Motor *motor);
bool motor_reset_fault(Motor *motor);
bool motor_set_target(Motor *motor, float rpm);
/* Signed PWM in [-1, 1]. Zero requests coast. Call at a fixed 10 ms interval. */
float motor_step(Motor *motor, uint16_t count, bool encoder_ok, float dt_s);

#endif
