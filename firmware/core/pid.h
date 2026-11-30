#ifndef SMARTDRIVE_PID_H
#define SMARTDRIVE_PID_H

#include <stdbool.h>

typedef enum { PID_MODE_P, PID_MODE_PI, PID_MODE_PID } PidMode;

typedef struct {
    PidMode mode;
    float kp;
    float ki;
    float kd;
    float derivative_tau_s;
} PidConfig;

typedef struct {
    PidConfig config;
    float integral;
    float previous_rpm;
    float derivative;
    bool has_previous_sample;
} Pid;

bool pid_init(Pid *pid, PidConfig config);
void pid_reset(Pid *pid);
/* Compute duty magnitude in [0, 1] using speed in the commanded direction. */
bool pid_step(Pid *pid, float target_rpm, float measured_rpm, float dt_s, float *duty);

#endif
