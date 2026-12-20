#include "pid.h"

#include <math.h>

static float clamp_duty(float value)
{
    return fminf(1.0f, fmaxf(0.0f, value));
}

bool pid_init(Pid *pid, PidConfig config)
{
    *pid = (Pid){.config = config};
    return (config.mode == PID_MODE_P || config.mode == PID_MODE_PI || config.mode == PID_MODE_PID) &&
           isfinite(config.kp) && config.kp >= 0.0f &&
           isfinite(config.ki) && config.ki >= 0.0f &&
           isfinite(config.kd) && config.kd >= 0.0f &&
           isfinite(config.derivative_tau_s) && config.derivative_tau_s >= 0.0f;
}

void pid_reset(Pid *pid)
{
    *pid = (Pid){.config = pid->config};
}

bool pid_step(Pid *pid, float target_rpm, float measured_rpm, float dt_s, float *duty)
{
    *duty = 0.0f;
    if (!isfinite(target_rpm) || !isfinite(measured_rpm) || !isfinite(dt_s) || dt_s <= 0.0f) {
        return false;
    }

    const PidConfig config = pid->config;
    const float error = target_rpm - measured_rpm;
    float derivative = 0.0f;
    if (config.mode == PID_MODE_PID && config.kd > 0.0f && pid->has_previous_sample) {
        /* Filter the measurement derivative to reduce the effect of encoder quantization. */
        const float alpha = dt_s / (config.derivative_tau_s + dt_s);
        const float slope = (measured_rpm - pid->previous_rpm) / dt_s;
        derivative = pid->derivative + alpha * (slope - pid->derivative);
    }
    const float proportional_and_derivative = config.kp * error - config.kd * derivative;
    const float increment = config.mode == PID_MODE_P ? 0.0f : config.ki * error * dt_s;
    const float candidate = pid->integral + increment;
    const float proposed = proportional_and_derivative + candidate;
    if (!isfinite(proposed)) {
        return false;
    }

    /* Freeze integration when it would drive an already saturated duty farther out. */
    if (!((proposed > 1.0f && increment > 0.0f) ||
          (proposed < 0.0f && increment < 0.0f))) {
        pid->integral = candidate;
    }
    pid->derivative = derivative;
    pid->previous_rpm = measured_rpm;
    pid->has_previous_sample = true;
    *duty = clamp_duty(proportional_and_derivative + pid->integral);
    return true;
}
