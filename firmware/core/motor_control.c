#include "motor_control.h"

#include <math.h>

static void clear_command(Motor *motor)
{
    motor->target_rpm = 0.0f;
    motor->pwm = 0.0f;
    motor->command_age_ticks = 0;
    motor->movement_ticks = 0;
    motor->stall_ticks = 0;
    motor->wrong_direction_ticks = 0;
    pid_reset(&motor->pid);
}

static void trip(Motor *motor, FaultCode code)
{
    fault_latch(&motor->faults, code);
    state_transition(&motor->state, MOTOR_TRIP);
    clear_command(motor);
}

bool motor_init(Motor *motor, MotorConfig config)
{
    *motor = (Motor){.config = config, .state = MOTOR_DISABLED};
    const bool pid_ok = pid_init(&motor->pid, config.pid);
    const bool encoder_ok = encoder_init(&motor->encoder, config.counts_per_rev, config.max_delta_counts);
    const float measurable_rpm = ((float)config.max_delta_counts * 60.0f * 0.99f) /
                                 (fmaxf(1.0f, (float)config.counts_per_rev) * MOTOR_DT_S);
    motor->configured = pid_ok && encoder_ok &&
                        isfinite(config.max_target_rpm) && config.max_target_rpm > 0.0f &&
                        config.max_target_rpm <= measurable_rpm &&
                        isfinite(config.reversal_rpm) && config.reversal_rpm >= 0.0f &&
                        config.reversal_rpm <= config.max_target_rpm;
    if (!motor->configured) {
        trip(motor, FAULT_CONFIG);
    }
    return motor->configured;
}

bool motor_enable(Motor *motor)
{
    if (!motor->configured || !motor->feedback_ok || fault_active(&motor->faults) ||
        !state_transition(&motor->state, MOTOR_ENABLE)) {
        return false;
    }
    clear_command(motor);
    return true;
}

void motor_disable(Motor *motor)
{
    state_transition(&motor->state, MOTOR_DISABLE);
    clear_command(motor);
}

bool motor_reset_fault(Motor *motor)
{
    if (!motor->configured || !motor->feedback_ok || !state_transition(&motor->state, MOTOR_RESET)) {
        return false;
    }
    fault_clear(&motor->faults);
    clear_command(motor);
    return true;
}

bool motor_set_target(Motor *motor, float rpm)
{
    if (motor->state != MOTOR_ENABLED) {
        return false;
    }
    if (!isfinite(rpm) || fabsf(rpm) > motor->config.max_target_rpm) {
        trip(motor, FAULT_TARGET);
        return false;
    }
    if (rpm == 0.0f) {
        motor->pwm = 0.0f;
        pid_reset(&motor->pid);
        motor->movement_ticks = 0;
        motor->stall_ticks = 0;
        motor->wrong_direction_ticks = 0;
    } else if (motor->target_rpm == 0.0f || (rpm < 0.0f) != (motor->target_rpm < 0.0f)) {
        pid_reset(&motor->pid);
        motor->movement_ticks = 0;
        motor->stall_ticks = 0;
        motor->wrong_direction_ticks = 0;
    }
    motor->target_rpm = rpm;
    motor->command_age_ticks = 0;
    return true;
}

float motor_step(Motor *motor, uint16_t count, bool encoder_ok, float dt_s)
{
    if (dt_s != MOTOR_DT_S) {
        motor->feedback_ok = false;
        motor->encoder.has_previous_count = false;
        trip(motor, FAULT_TIMING);
        return 0.0f;
    }
    if (!motor->configured) {
        return 0.0f;
    }
    motor->feedback_ok = encoder_sample(&motor->encoder, count, encoder_ok, dt_s,
                                         &motor->measured_rpm);
    if (!motor->feedback_ok) {
        /* A seed sample is normal while disabled. A missing sample while enabled is a fault. */
        if (!encoder_ok || !motor->encoder.has_previous_count || motor->state == MOTOR_ENABLED) {
            trip(motor, FAULT_ENCODER);
        }
        return 0.0f;
    }
    if (motor->state != MOTOR_ENABLED) {
        return 0.0f;
    }
    if (motor->command_age_ticks >= MOTOR_TIMEOUT_TICKS) {
        trip(motor, FAULT_TIMEOUT);
        return 0.0f;
    }

    ++motor->command_age_ticks;
    const float direction = motor->target_rpm < 0.0f ? -1.0f : 1.0f;
    const float directional_rpm = direction * motor->measured_rpm;
    const bool low_speed = fabsf(motor->target_rpm) < 12.0f;
    /* At crawling speed allow longer startup and count even one encoder edge
       as movement. A frozen encoder must not let the PI saturate indefinitely. */
    const bool stationary = low_speed ? motor->measured_rpm == 0.0f :
                                       fabsf(motor->measured_rpm) < 2.0f;
    motor->stall_ticks = motor->target_rpm != 0.0f && fabsf(motor->pwm) >= 0.5f && stationary ?
        (uint16_t)(motor->stall_ticks + 1U) : 0U;
    if (motor->stall_ticks >= (low_speed ? 150U : 70U)) {
        trip(motor, FAULT_STALL);
        return 0.0f;
    }
    if (!low_speed) {
        if (motor->movement_ticks < UINT16_MAX) {
            ++motor->movement_ticks;
        }
        motor->wrong_direction_ticks = motor->movement_ticks >= 80U &&
            directional_rpm < -6.0f ?
            (uint16_t)(motor->wrong_direction_ticks + 1U) : 0U;
        if (motor->wrong_direction_ticks >= 30U) {
            trip(motor, FAULT_DIRECTION);
            return 0.0f;
        }
    } else {
        motor->movement_ticks = 0;
        motor->wrong_direction_ticks = 0;
    }
    if (motor->target_rpm == 0.0f || directional_rpm < -motor->config.reversal_rpm ||
        direction * motor->pwm < 0.0f) {
        motor->pwm = 0.0f;
        pid_reset(&motor->pid);
        return 0.0f;
    }

    float duty;
    if (!pid_step(&motor->pid, fabsf(motor->target_rpm), directional_rpm, dt_s, &duty)) {
        trip(motor, FAULT_PID);
        return 0.0f;
    }
    motor->pwm = direction * duty;
    return motor->pwm;
}
